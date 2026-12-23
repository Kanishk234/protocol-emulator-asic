#!/usr/bin/env python3
"""Connect raw START/address RX, native guard and fabric ACK availability.

Only the first address is covered. L1 uses its separately proved CTRL boundary;
U0 ACK waveform and later memory/read/recovery remain outside this proof.
"""
import argparse
import json
from pathlib import Path
import shutil
import sys

from formal_channels import ROOT, run, sha, DEPTH1_LOAD, corrupt_depth1_token, replace_unique
from formal_i2c_prefix_composition import configuration, image_files, replace_once
from formal_i2c_ack_hold import HARNESS as ACK
from formal_i2c_wire_rx import RTL as RX_RTL
from formal_i2c_ack_rx import observe_frame

sys.path.insert(0, str(ROOT / 'tools'))
from tripc.compiler import compile_file
from tripc.response import compiled_image_hash
import tripwire_spec as S

RTL = RX_RTL + ['trw_lane.v', 'trw_alu.v', 'trw_fabric.v', 'trw_chan_port.v']


def projection_dependency(image, receipt):
    required = {'src/'+name for name in ['trw_lane.v','trw_alu.v','trw_defs.vh','trw_assert.vh']}
    required.update(['formal/props/i2c_event_projection.sv','scripts/formal_i2c_event_projection.py',
        'scripts/formal_channels.py','scripts/formal_i2c_prefix_composition.py',
        'programs/i2c_target_eeprom_guard.trw','tools/tripwire_spec.py','spec/tripwire.yaml'])
    for package in ['tripc','tripsim']:
        required.update(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    if set(receipt['source_sha256']) != required:
        raise ValueError('Incomplete EVENT projection source inventory')
    for name,digest in receipt['source_sha256'].items():
        if sha(ROOT/name) != digest:
            raise ValueError('Changed EVENT projection source: '+name)
    if receipt['compiled_image_sha256'] != compiled_image_hash(image):
        raise ValueError('Changed EVENT projection image')
    if receipt['proofs']['safety']['status'] != 'PASS' or receipt['proofs']['safety']['engine'] != 'abc pdr':
        raise ValueError('Missing unbounded EVENT projection proof')
    cover=receipt['proofs']['reachable']
    if cover['status'] != 'PASS' or len(cover['cover_steps']) != 2 or len(cover['witnesses_sha256']) != 2:
        raise ValueError('Missing EVENT polarity covers')
    for name in ['lose_polarity','erase_data']:
        fault=receipt['mutation_controls'][name]
        if fault['status'] != 'FAIL' or not fault['witnesses_sha256']:
            raise ValueError('Missing EVENT projection fault witness: '+name)
    return dict(compiled_image_sha256=receipt['compiled_image_sha256'],
        proofs=receipt['proofs'],mutation_controls=receipt['mutation_controls'],
        release_premise='Monotone until sequence changes; asserted on actual native fabric in composed harness')


def memory_dependency(image, receipt):
    """Bind the substituted CTRL behavior to the recorded native L1 proof.

    This checks committed source-bound evidence, not locally retained raw logs.
    The integration harness separately asserts its CTRL-only input premise.
    """
    if receipt['compiled_image_sha256'] != compiled_image_hash(image):
        raise ValueError('Changed memory-lemma image')
    required = {'src/' + name for name in ['trw_lane.v', 'trw_alu.v', 'trw_fabric.v',
        'trw_chan_prod.v', 'trw_chan_port.v', 'trw_pin_tx.v', 'trw_defs.vh', 'trw_assert.vh']}
    required.update(['programs/i2c_target_eeprom_guard.trw', 'tools/tripwire_spec.py',
        'spec/tripwire.yaml', 'scripts/formal_channels.py',
        'scripts/formal_i2c_delimiter_service.py', 'scripts/formal_i2c_guard_service.py',
        'scripts/formal_i2c_ack_hold.py', 'scripts/formal_i2c_prefix_composition.py',
        'scripts/formal_task_runtime.py'])
    for package in ['tripc', 'tripsim']:
        required.update(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    if set(receipt['source_sha256']) != required:
        raise ValueError('Incomplete memory-lemma source inventory')
    for name, digest in receipt['source_sha256'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Changed memory-lemma source: ' + name)
    proof = receipt['results']['memory']
    if proof['safety']['status'] != 'PASS' or proof['safety']['engine'] != 'abc pdr':
        raise ValueError('Missing native unbounded memory lemma')
    cover = proof['reachable']
    if cover['status'] != 'PASS' or len(cover['cover_steps']) != 2 or len(cover['witnesses_sha256']) != 2:
        raise ValueError('Missing native memory covers')
    for name in ['no_dequeue', 'memory_emits']:
        control = receipt['results'][name]
        if control['status'] != 'FAIL' or not control['witnesses_sha256']:
            raise ValueError('Missing memory fault witness: ' + name)
    return dict(compiled_image_sha256=receipt['compiled_image_sha256'],
                evidence_kind='Validated committed source-bound receipt; raw historical logs not rechecked here',
                memory=proof, controls={name: receipt['results'][name]
                                       for name in ['no_dequeue', 'memory_emits']})


def default_producer_transport(text):
    """Select the unparameterized proof instance's default depth-one body."""
    if 'parameter EXTRA_SLOT' not in text:
        if text.count('module trw_chan_prod (') != 1:
            raise ValueError('Review changed payload-independent transport: producer default')
        return text
    header = 'module trw_chan_prod #(\n    parameter EXTRA_SLOT = 0\n) ('
    start = 'if (EXTRA_SLOT == 0) begin : g_depth1'
    end = 'end else begin : g_depth2'
    if any(text.count(anchor) != 1 for anchor in (header, start, end)):
        raise ValueError('Review changed payload-independent transport: producer default')
    body, tail = text.split(start, 1)
    depth1, unused = tail.split(end, 1)
    if 'generate' not in body or 'endgenerate' not in unused:
        raise ValueError('Review changed payload-independent transport: producer branches')
    return depth1


def prepare(folder):
    folder.mkdir(parents=True, exist_ok=True)
    image, compiler_report = compile_file(ROOT / 'programs/i2c_target_eeprom_guard.trw')
    expected = [('U1.tx', 'L0.O1', 'blocking', 2),
                ('L0.I0', 'U0.rx', 'blocking', 15),
                ('L0.I1', 'L1.O0', 'blocking', 15),
                ('U0.tx', 'L0.O0', 'blocking', 15),
                ('L1.I1', 'L0.O1', 'blocking', 15)]
    if [tuple(row) for row in image['connect']] != expected:
        raise ValueError('Review changed first-address topology')
    # The projection can cross storage only while control ignores payload
    # and the sole U0.rx subscriber is the exact proved L0 image.
    transport_anchors = {
        'trw_chan_prod.v': ['assign free = !valid || all_taken;',
            'assign load = load_req && free;', "seq   <= !seq;", 'tok   <= tok_in;'],
        'trw_chan_port.v': ['wire accepted = accept[s_tok[17:16]];',
            'assign avail    = present && accepted;', 'assign head     = s_tok;',
            'wire took     = avail && take;', 'wire filtered = present && !accepted;'],
    }
    for name, anchors in transport_anchors.items():
        text = (ROOT/'src'/name).read_text()
        if name == 'trw_chan_prod.v':
            text = default_producer_transport(text)
        if any(text.count(anchor) != 1 for anchor in anchors):
            raise ValueError('Review changed payload-independent transport: '+name)
    fixture = (ROOT/'formal/props/i2c_first_address.sv').read_text()
    if fixture.count('trw_chan_prod source(') != 1:
        raise ValueError('Review changed payload-independent transport: proof instance')
    if image['pins']['U1'] != dict(pin_a=S.PADS['uo7'], txmode='clkgen', idle=1, period=2):
        raise ValueError('Review changed guard configuration')
    if image['lanes']['L0']['states'] != dict(IDLE=0, ADDR=1, ACKQ=2, RW=3, XFER=4, FWD=5, RT=6):
        raise ValueError('Review changed initial state or compiled proof states')
    if image['own'] != [[16, 0], [15, 1]]:
        raise ValueError('Review changed static ownership')
    if list(S.FABRIC_PRODUCERS) != ['U0.rx', 'U1.rx', 'U2.rx', 'U3.rx',
                              'L0.O0', 'L0.O1', 'L1.O0', 'L1.O1', 'HOST_IN']:
        raise ValueError('Review changed producer indices')
    if list(S.FABRIC_CONSUMERS) != ['L0.I0', 'L0.I1', 'L1.I0', 'L1.I1',
                              'U0.tx', 'U1.tx', 'U2.tx', 'U3.tx', 'HOST_OUT']:
        raise ValueError('Review changed consumer indices')
    rx_expected = dict(pin_a=16, pin_b=17, pin_c=15, c_active=1, c_oe=True,
                       rxmode='linked_rx', rx_edge='rise', order='msb', rx_nbits=8,
                       rx_nbits2=1, rx_echo=False, ev_edge='both', ev_qual=1,
                       ev_reset=True, idle=1, od=True, txmode='shift',
                       tx_edge='fall', tx_lentok=True)
    if image['pins']['U0'] != rx_expected:
        raise ValueError('Review changed receiver configuration')
    for name in RTL:
        shutil.copyfile(ROOT / 'src' / name, folder / name)
    observe_frame(folder)
    path = folder/'trw_pin_tx.v'
    original = path.read_text()
    old = '    output wire [29:0] formal_tx\n'
    new = '    output wire [29:0] formal_tx,\n    output wire [39:0] formal_guard,\n    output wire [16:0] formal_cursor\n'
    observed = replace_once(original, old, new)
    anchor = '    wire m_shift ='
    export = '    assign formal_guard = {bt,cn,p_act,ph,p_first,pend_v,p_sw,w_v};\n    assign formal_cursor = {eq[15],cf,er};\n'
    observed = replace_once(observed, anchor, export+anchor)
    if replace_once(replace_once(observed, export+anchor, anchor), new, old) != original:
        raise ValueError('Guard observation changed native functional text')
    path.write_text(observed)
    # Expose only read-only native state for relational induction. Reversing
    # each export restores the original functional text exactly.
    exports = {
        'trw_lane.v': [
            ('    output wire                         dbg_rz\n',
             '    output wire                         dbg_rz,\n    output wire [25:0] formal_action,\n    output wire [7:0] formal_pipeline,\n    output wire [15:0] formal_operand,\n    output wire [1:0] formal_tag\n'),
            ('    localparam SB =',
             '    assign formal_action={ex_op,ex_dst,ex_asrc,ex_bsel,ex_imm,ex_dfe,ex_df,ex_ot,ex_kt};\n    assign formal_pipeline={ex_slot,ex_rt,ex_ld,resv,acc_v,ret};\n    assign formal_operand=a_lat;\n    assign formal_tag=a_tag;\n    localparam SB =')],
        'trw_fabric.v': [
            ('    output wire [71:0] dropped\n', '    output wire [71:0] dropped,\n    output wire [8:0] formal_last,\n    output wire [8:0] formal_decode\n'),
            ('    wire [8:0] en, tap, blk, lseq;',
             '    assign formal_last=lseq;\n    wire [8:0] en, tap, blk, lseq;')],
    }
    exports['trw_chan_port.v'] = [
        ('    output wire [7:0]      dropped\n',
         '    output wire [7:0]      dropped,\n    output wire formal_decode_ok\n'),
        ('    reg [N-1:0] select_mask;',
         "    reg [N-1:0] select_mask;\n    assign formal_decode_ok=(select_mask==({{(N-1){1'b0}},1'b1} << sel));")]
    for index in range(9):
        anchor=f'.last_seq (lseq[{index}]), .dropped'
        exports['trw_fabric.v'].append((anchor,f'.last_seq (lseq[{index}]), .formal_decode_ok(formal_decode[{index}]), .dropped'))
    for name, edits in exports.items():
        path=folder/name;original=path.read_text();observed=original
        for old,new in edits:observed=replace_once(observed,old,new)
        restored=observed
        for old,new in reversed(edits):restored=replace_once(restored,new,old)
        if restored!=original:raise ValueError('Observation changed native '+name)
        path.write_text(observed)
    hex_files = image_files(folder, image['lanes']['L0'])

    def expression(kind):
        expr = "9'd0" if kind == 'we' else "4'd0"
        for i, (consumer, producer, _, accept) in reversed(list(enumerate(expected))):
            value = (1 << S.FABRIC_CONSUMERS.index(consumer) if kind == 'we' else
                     S.LEGAL_SOURCES[consumer].index(producer) if kind == 'sel' else accept)
            expr = f"boot=={5+i}?{9 if kind == 'we' else 4}'d{value}:({expr})"
        return expr

    start = ACK.index('    trw_pin_tx #(')
    guard = ACK[start:ACK.index('    );', start) + len('    );')]
    replacements = [('FULL(1)', 'FULL(0)'), ('.live(running)', '.live(active)'),
                    ('.b_rise(rise), .b_fall(fall)', ".b_rise(1'b0), .b_fall(1'b0)"),
                    ('.tx_avail(command_available)', '.tx_avail(available[5])'),
                    ('.tx_tag(`TRW_TAG_DATA)', '.tx_tag(heads[107:106])'),
                    (".tx_data({15'd0,!ack})", '.tx_data(heads[105:90])'),
                    ('.tx_take(take)', '.tx_take(guard_take)'),
                    ('.lvl(level), .oe(oe)', '.lvl(guard_level), .oe(guard_oe)'),
                    ('.late_set(late)', '.late_set(guard_late)')]
    for old, new in replacements:
        guard = replace_once(guard, old, new)
    guard_cfg = sum(int(w, 16) << (16*i) for i, w in enumerate(image['pin_regs']['U1']))
    guard = replace_once(guard, '.late_set(guard_late)',
                         '.late_set(guard_late), .formal_guard(guard_state), .formal_cursor(guard_cursor)')
    guard = f"    localparam [`TRW_PC_BITS-1:0] CFG=352'h{guard_cfg:088x};\n" + guard
    rx_cfg = sum(int(w, 16) << (16*i) for i, w in enumerate(image['pin_regs']['U0']))
    values = dict(GUARD=guard, RX_CFG=f"352'h{rx_cfg:088x}",
                  CFG_WE=expression('we'), CFG_SEL=expression('sel'),
                  CFG_ACCEPT=expression('accept'), ADDRESS=f"8'd{image['params']['ADDR'] << 1}")
    states=0
    for consumer,producer,mode,accept in expected:
        index=S.FABRIC_CONSUMERS.index(consumer)
        states|=(accept<<6 | S.LEGAL_SOURCES[consumer].index(producer)<<2 | 1)<<(10*index)
    values['PORT_STATES']=f"90'h{states:023x}"
    words=[int(w,0) for w in image['lanes']['L0']['slots']]
    words += [0]*(12-len(words))
    values['IMAGE_INVARIANTS']='\n'.join(
        [f"        assert(image[{i}]==`TRW_SLOT_BITS'h{w:014x});" for i,w in enumerate(words)] +
        [f"        assert(constants[{i}]==16'h{w:04x});" for i,w in enumerate(image['lanes']['L0']['k'])] +
        [f"        assert(regs[{i}]==16'h{w:04x});" for i,w in enumerate(image['lanes']['L0']['regs'])])
    fields=['OP','DST','ASRC','BSEL','IMM','DFE','DF','OT','KT']
    for label,index in [('START',0),('COMPARE',2),('ACK',3),('DROP',4),('DIRECTION',5)]:
        word=int(image['lanes']['L0']['slots'][index],0)
        action=0
        for field in fields:
            bit,width=S.SLOT_FIELDS[field]
            action=(action<<width)|((word>>bit)&((1<<width)-1))
        values['ACTION_'+label]=f"26'h{action:07x}"
    text = (ROOT / 'formal/props/i2c_first_address.sv').read_text()
    for key, value in values.items():
        text = text.replace('@' + key + '@', value)
    if '@' in text.replace('@(posedge clk)', ''):
        raise ValueError('Unexpanded first-address template')
    (folder / 'service.sv').write_text(text)
    config = configuration('i2c_first_address', RTL, hex_files, 160)
    config = config.replace('proof: mode prove', 'proof: mode prove\nproof: depth 32')
    config = config.replace('proof: abc pdr', 'proof: smtbmc z3')
    read = 'read -formal -sv -I. ' + ' '.join(RTL) + ' service.sv'
    config = replace_once(config, read, 'proof: ' + read + '\ncover: ' +
                          read.replace('-sv -I.', '-sv -DTRW_FIRST_ADDRESS_WITNESS -I.'))
    (folder / 'proof.sby').write_text(config)
    return image, compiler_report


def inject_fault(folder, name):
    """Mutate an actual service path; retain the safety oracle and ROM binding."""
    if name == 'missing_guard':
        path=folder/'service.sv'
        path.write_text(replace_once(path.read_text(), '.tx_avail(available[5])', ".tx_avail(1'b0)"))
    elif name == 'corrupt_rx':
        path=folder/'trw_chan_prod.v'
        text = path.read_text()
        body = default_producer_transport(text)
        if len(DEPTH1_LOAD.findall(body)) != 1:
            raise ValueError('Review changed default producer mutation boundary')
        path.write_text(replace_unique(text, DEPTH1_LOAD, corrupt_depth1_token, name))
    elif name == 'no_dequeue':
        path=folder/'slots.hex'
        slots=[int(w,16) for w in path.read_text().split()]
        old=slots[0]
        bit,_=S.SLOT_FIELDS['DQ']
        slots[0] &= ~(1<<bit)
        if slots[0]==old: raise ValueError('No dequeue bit to mutate')
        path.write_text(''.join(f'{w:014x}\n' for w in slots))
        # Bind this deliberately different fixture to its actual ROM bytes.
        # A failure must come from service behavior, not inconsistent ROM values.
        path=folder/'service.sv'
        path.write_text(replace_once(path.read_text(),
            f"assert(image[0]==`TRW_SLOT_BITS'h{old:014x});",
            f"assert(image[0]==`TRW_SLOT_BITS'h{slots[0]:014x});"))
    else:
        raise ValueError('Unknown first-address control: '+name)


def main(bounded=False):
    out = ROOT / ('build/formal_i2c_first_address_bounded' if bounded else
                  'build/formal_i2c_first_address')
    out.mkdir(parents=True, exist_ok=True)
    (out / 'result.json').unlink(missing_ok=True)
    inputs = ['src/' + p for p in RTL] + [
        'src/trw_chip.v', 'formal/props/i2c_first_address.sv',
        'scripts/formal_i2c_first_address.py', 'scripts/formal_i2c_wire_rx.py',
        'scripts/formal_i2c_ack_rx.py',
        'scripts/formal_i2c_prefix_composition.py', 'scripts/formal_i2c_ack_hold.py',
        'scripts/formal_i2c_delimiter_service.py', 'scripts/formal_channels.py',
        'programs/i2c_target_eeprom_guard.trw', 'tools/tripwire_spec.py', 'spec/tripwire.yaml',
        'docs/reports/phase4_i2c_prefix_composition.json',
        'docs/reports/phase4_i2c_event_projection.json']
    for package in ['tripc', 'tripsim']:
        inputs += sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    before = {p: sha(ROOT/p) for p in inputs}
    folder = out/'native'
    image, report = prepare(folder)
    dependency = memory_dependency(image, json.loads(
        (ROOT/'docs/reports/phase4_i2c_prefix_composition.json').read_text()))
    projection = projection_dependency(image, json.loads(
        (ROOT/'docs/reports/phase4_i2c_event_projection.json').read_text()))
    if bounded:
        config = (folder/'proof.sby').read_text()
        config = config.replace('proof: mode prove\nproof: depth 32', 'proof: mode bmc\nproof: depth 160')
        config = config.replace('proof: smtbmc z3', 'proof: abc bmc3')
        (folder/'proof.sby').write_text(config)
    proofs = {task: run('proof.sby', folder, task, out/task, 'PASS', engine)
              for task, engine in [('safety', 'abc bmc3' if bounded else 'smtbmc z3'),
                                   ('reachable', 'smtbmc z3')]}
    if not bounded and 'successful proof by k-induction.' not in (out/'safety.log').read_text():
        raise ValueError('No unbounded induction success')
    controls = {}
    for name in ['missing_guard', 'corrupt_rx', 'no_dequeue']:
        fault = out/(name+'-source')
        prepare(fault)
        inject_fault(fault,name)
        config = (fault/'proof.sby').read_text()
        config = config.replace('proof: mode prove\nproof: depth 32', 'proof: mode bmc\nproof: depth 160')
        config = config.replace('proof: read -formal -sv -I.',
                                'proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.')
        (fault/'proof.sby').write_text(config)
        controls[name] = run('proof.sby', fault, 'safety', out/name, 'FAIL', 'smtbmc z3')
    if before != {p: sha(ROOT/p) for p in inputs}:
        raise ValueError('First-address proof sources changed')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before, proofs=proofs,
        mutation_controls=controls, memory_dependency=dependency, event_projection=projection,
        safety_kind='160-step BMC diagnostic; not unbounded' if bounded else 'unbounded k-induction',
        safety_depth=160 if bounded else None,
        compiler_report=report, compiled_image_sha256=compiled_image_hash(image),
        scope='Raw sampled START and one address byte through native synchronizer, '
        'full U0 RX, actual blocking producer release, compiled L0/full fabric and '
        'lean guard. START hold >=40 clocks, bit high/low >=4, arbitrary pauses. '
        'First matching ACK command available within nine observer clocks. '
        'Direct uo7 guard feedback; proved CTRL-only L1 reduction ends at first '
        'command visibility. No U0 TX command consumption/waveform, later memory, '
        'read data, recovery or complete L5b acceptance.', phase4_gate_complete=False), indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bounded', action='store_true',
                        help='160-step diagnostic only; does not close L5b')
    main(bounded=parser.parse_args().bounded)
