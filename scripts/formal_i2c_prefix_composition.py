#!/usr/bin/env python3
"""Compose a native CTRL-only memory lemma with START/guard/address delivery.

This is a first-ACK token proof, not native wire RX or the U0 ACK waveform.
The memory-side premise is asserted at the guard-side boundary, not assumed.
"""
import json
from pathlib import Path
import shutil
import sys

from formal_channels import ROOT, run, sha
from formal_i2c_delimiter_service import HARNESS as MEMORY
from formal_i2c_guard_service import HARNESS as GUARD
from formal_i2c_ack_hold import HARNESS as ACK

sys.path.insert(0, str(ROOT / 'tools'))
from tripc.compiler import compile_file
from tripc.response import compiled_image_hash
import tripwire_spec as S


# ABC gives each statement a slice of real time (-l, which SBY sets), so one input can take 30 s or more than 600 s
# (BUGS #192). For the guard, simplify the circuit first and switch the slices off with a second -l. Same statements.
STEADY = 'proof: abc dc2; scorr; dc2; pdr -l\n'


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Changed proof boundary: ' + old)
    return text.replace(old, new)


def image_files(folder, lane, prefix=''):
    values = {'slots': ([int(w, 0) for w in lane['slots']] + [0] * (12 - len(lane['slots'])), 14),
              'regs': (lane['regs'], 4), 'k': (lane['k'], 4)}
    for name, (words, width) in values.items():
        (folder / (prefix + name + '.hex')).write_text(''.join(f'{w:0{width}x}\n' for w in words))
    return [prefix + name + '.hex' for name in values]


def configuration(top, rtl, hex_files, depth):
    return f'''[tasks]
safety proof
reachable cover
[options]
proof: mode prove
cover: mode cover
cover: depth {depth}
[engines]
proof: abc pdr
cover: smtbmc z3
[script]
read -formal -sv -I. {' '.join(rtl)} service.sv
prep -top {top} -flatten
techmap
opt -fast
setundef -anyseq
[files]
''' + '\n'.join(rtl + hex_files + ['service.sv']) + '\n'


def positive(folder, output, label):
    # Only the unbounded guard proof gets a longer limit. It takes about 20 s with STEADY.
    if label == 'guard':
        from formal_task_runtime import run_task
        safety = run_task('proof.sby', folder, 'safety', output / 'guard-safety',
                          'PASS', 'abc pdr', timeout_seconds=600)
    else:
        safety = run('proof.sby', folder, 'safety', output / (label + '-safety'),
                     'PASS', 'abc pdr')
    return {'safety': safety,
            'reachable': run('proof.sby', folder, 'reachable',
                             output / (label + '-reachable'), 'PASS', 'smtbmc z3')}


def control(folder, output, label, changed_file, changed_text, depth):
    target = output / (label + '-source')
    target.mkdir(exist_ok=True)
    for path in folder.iterdir():
        if path.is_file():
            shutil.copyfile(path, target / path.name)
    (target / changed_file).write_text(changed_text)
    config = (target / 'proof.sby').read_text()
    config = config.replace('proof: mode prove', f'proof: mode bmc\nproof: depth {depth}')
    config = config.replace(STEADY, 'proof: abc pdr\n')
    config = replace_once(config, 'proof: abc pdr', 'proof: smtbmc z3')
    (target / 'proof.sby').write_text(config)
    return run('proof.sby', target, 'safety', output / label, 'FAIL', 'smtbmc z3')


def main():
    out = ROOT / 'build/formal_i2c_prefix_composition'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'result.json').unlink(missing_ok=True)
    rtl = ['trw_lane.v', 'trw_alu.v', 'trw_fabric.v', 'trw_chan_prod.v',
           'trw_chan_port.v', 'trw_pin_tx.v', 'trw_defs.vh', 'trw_assert.vh']
    inputs = ['src/' + name for name in rtl] + [
        'programs/i2c_target_eeprom_guard.trw', 'tools/tripwire_spec.py', 'spec/tripwire.yaml',
        'scripts/formal_channels.py', 'scripts/formal_i2c_delimiter_service.py',
        'scripts/formal_i2c_guard_service.py', 'scripts/formal_i2c_ack_hold.py',
        'scripts/formal_i2c_prefix_composition.py', 'scripts/formal_task_runtime.py']
    for package in ['tripc', 'tripsim']:
        inputs += sorted(str(p.relative_to(ROOT)) for p in (ROOT / 'tools' / package).rglob('*.py'))
    before = {name: sha(ROOT / name) for name in inputs}
    image, report = compile_file(ROOT / 'programs/i2c_target_eeprom_guard.trw')
    connections = image['connect']
    if len(connections) != 5 or any(mode != 'blocking' for _, _, mode, _ in connections):
        raise ValueError('Review changed I2C topology')
    if (image['lanes']['L0']['states']['IDLE'] != 0
            or image['lanes']['L0']['states']['ADDR'] != 1
            or image['lanes']['L1']['states']['M_IDLE'] != 0):
        raise ValueError('Review changed prefix state encodings')

    memory = out / 'memory'
    memory.mkdir(exist_ok=True)
    memory_rtl = ['trw_lane.v', 'trw_alu.v', 'trw_chan_prod.v', 'trw_chan_port.v',
                  'trw_defs.vh', 'trw_assert.vh']
    memory_hex = image_files(memory, image['lanes']['L1'])
    for name in memory_rtl:
        shutil.copyfile(ROOT / 'src' / name, memory / name)
    text = replace_once(MEMORY, '    wire [3:0] flags;', '    wire [3:0] flags;\n    wire memory;')
    text = replace_once(text, '.mem_en(),.mem_we()', '.mem_en(memory),.mem_we()')
    text = replace_once(text, '        if(running) assume(!publish||free);', '''        if(running) begin
            assume(!publish||free);
            assume(!publish||word[17:16]==`TRW_TAG_CTRL);
            assert(!memory && out_valid==0);
        end''')
    text = replace_once(text, '            cover(flags[3]);\n', '')
    text = replace_once(text, '            cover(out_valid[0] && !release_mask[0]);\n', '')
    (memory / 'service.sv').write_text(text)
    (memory / 'proof.sby').write_text(configuration('delimiter_service', memory_rtl, memory_hex, 48))
    results = {'memory': positive(memory, out, 'memory')}
    slots = [int(w, 16) for w in (memory / 'slots.hex').read_text().split()]
    bit, _ = S.SLOT_FIELDS['DQ']
    wrong = [w & ~(1 << bit) if i < 2 else w for i, w in enumerate(slots)]
    results['no_dequeue'] = control(memory, out, 'no-dequeue', 'slots.hex',
        ''.join(f'{w:014x}\n' for w in wrong), 16)
    bit, width = S.SLOT_FIELDS['DST']
    wrong = list(slots)
    wrong[0] = (wrong[0] & ~(((1 << width) - 1) << bit)) | S.DST['O0'] << bit
    results['memory_emits'] = control(memory, out, 'memory-emits', 'slots.hex',
        ''.join(f'{w:014x}\n' for w in wrong), 16)

    guard = out / 'guard'
    guard.mkdir(exist_ok=True)
    for name in rtl:
        shutil.copyfile(ROOT / 'src' / name, guard / name)
    guard_hex = image_files(guard, image['lanes']['L0'], 'l0_')
    lane = '''    reg [`TRW_SLOT_BITS-1:0] image0[0:11];
    reg [15:0] regs0[0:3],k0[0:3];
    initial begin
        $readmemh("l0_slots.hex",image0);
        $readmemh("l0_regs.hex",regs0);
        $readmemh("l0_k.hex",k0);
    end
    wire [12*`TRW_SLOT_BITS-1:0] slots0;
    genvar g0;
    generate for(g0=0;g0<12;g0=g0+1) begin
        assign slots0[g0*`TRW_SLOT_BITS +: `TRW_SLOT_BITS]=image0[g0];
    end endgenerate
    trw_lane lane0(.clk(clk),.rst_n(rst_n),.run(running),.step(1'b0),
        .slots(slots0),.k({k0[3],k0[2],k0[1],k0[0]}),.time_now(tnow),
        .in_avail(available[1:0]),.in_head(heads[35:0]),.in_take(ltake[0]),
        .out_all_taken(released[5:4]),.out_valid(lvalid[0]),.out_seq(lseq[0]),
        .out_load(lload[0]),.out_tok(ltoken[0]),.my_slot(tnow[1:0]==0),
        .mem_rdata(16'd0),.mem_en(memory[0]),.mem_we(),.mem_addr(),.mem_wdata(),
        .host_we(boot>=1 && boot<=4),.host_sel(boot-1'b1),.host_wdata(regs0[(boot-1'b1)&3]),
        .dbg_regs(),.dbg_state(),.dbg_flags(),.dbg_pend(),.dbg_rpc(),
        .dbg_rir_valid(),.dbg_rir(),.dbg_rz());
    // Exact observable L1 boundary, justified by the native memory lemma.
    assign lvalid[1]=0;
    assign lseq[1]=0;
    assign lload[1]=0;
    assign ltoken[1]=0;
    assign memory[1]=0;
    assign ltake[1]={running && available[3] && heads[71:70]==`TRW_TAG_CTRL,1'b0};
    always @(posedge clk) if(running) begin
        assert(!available[2]);
        if(available[3]) assert(heads[71:70]==`TRW_TAG_CTRL);
    end
'''
    def config_value(kind):
        expression = "9'd0" if kind == 'we' else "4'd0"
        for i, (consumer, producer, _, accept) in reversed(list(enumerate(connections))):
            value = (1 << S.FABRIC_CONSUMERS.index(consumer) if kind == 'we' else
                     S.LEGAL_SOURCES[consumer].index(producer) if kind == 'sel' else accept)
            expression = f"boot=={5+i}?{9 if kind=='we' else 4}'d{value}:({expression})"
        return expression
    if image['pins']['U1'] != dict(pin_a=S.PADS['uo7'], txmode='clkgen', idle=1, period=2):
        raise ValueError('Review changed guard configuration')
    cfg = sum(int(w, 16) << (16 * i) for i, w in enumerate(image['pin_regs']['U1']))
    first = ACK.index('    trw_pin_tx #(')
    tx = ACK[first:ACK.index('    );', first) + len('    );')]
    gp = S.FABRIC_CONSUMERS.index('U1.tx')
    for old, new in [('FULL(1)', 'FULL(0)'), ('.live(running)', '.live(boot>=10)'),
        ('.b_rise(rise), .b_fall(fall)', ".b_rise(1'b0), .b_fall(1'b0)"),
        ('.tx_avail(command_available)', f'.tx_avail(available[{gp}])'),
        ('.tx_tag(`TRW_TAG_DATA)', f'.tx_tag(heads[{18*gp+17}:{18*gp+16}])'),
        (".tx_data({15'd0,!ack})", f'.tx_data(heads[{18*gp+15}:{18*gp}])'),
        ('.tx_take(take)', '.tx_take(guard_take)')]:
        tx = replace_once(tx, old, new)
    ack_port = S.FABRIC_CONSUMERS.index('U0.tx')
    address = image['params']['ADDR'] << 1
    values = dict(ARRIVAL_TIME='clock>=42 && address_arrives', ADDRESS=f"8'd{address}",
        WRITE_ADDRESS=f"8'd{address}", READ_ADDRESS=f"8'd{address|1}",
        CFG_WE=config_value('we'), CFG_SEL=config_value('sel'), CFG_ACCEPT=config_value('accept'),
        LANES=lane, GUARD_CFG=f"352'h{cfg:088x}", GUARD=tx, ACK_PORT=str(ack_port),
        ACK_HI=str(18*ack_port+17), ACK_LO=str(18*ack_port))
    text = GUARD
    for name, value in values.items():
        text = text.replace('@' + name + '@', value)
    (guard / 'service.sv').write_text(text)
    (guard / 'proof.sby').write_text(replace_once(
        configuration('i2c_guard_service', rtl, guard_hex, 96), 'proof: abc pdr\n', STEADY))
    results['guard'] = positive(guard, out, 'guard')
    anchor = '    wire [3:0] cfg_accept=' + config_value('accept') + ';'
    index = next(i for i, row in enumerate(connections) if row[0] == 'U1.tx')
    mask = connections[index][3]
    changed = replace_once(anchor, f"boot=={5+index}?4'd{mask}", f"boot=={5+index}?4'd0")
    results['missing_guard'] = control(guard, out, 'missing-guard', 'service.sv',
        replace_once(text, anchor, changed), 80)
    if before != {name: sha(ROOT / name) for name in inputs}:
        raise ValueError('Composition source changed')
    result = dict(source_sha256=before, compiled_image_sha256=compiled_image_hash(image),
        results=results, compiler_report=report, scope='Native CTRL-only L1 proves immediate '
        'input consumption, no output tokens and no SRAM access. L0/full fabric/guard '
        'proves that CTRL-only boundary before first ACK, and matching first-address ACK '
        'delivery within six clocks of RX publication for any event gap >=40 clocks. '
        'The L1 reduction is justified by its separate native lemma; its input premise '
        'is asserted in the guard proof. Abstract RX tokens; no native wire RX, U0 ACK '
        'waveform, subsequent reads/writes or memory-data claim.',
        phase4_gate_complete=False)
    (out / 'result.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
