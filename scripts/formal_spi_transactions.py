#!/usr/bin/env python3
"""Check repeated native SPI transfers with real receive contention and CS gating."""
import json
import shutil
import sys

from formal_channels import ROOT, run, sha

sys.path.insert(0, str(ROOT / 'tools'))
from tripc.compiler import compile_file


def main():
    out = ROOT / 'build/formal_spi_transactions'
    # A failed rerun must not leave an old acceptance receipt at this path.
    (out / 'result.json').unlink(missing_ok=True)
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    rtl = ['trw_defs.vh', 'trw_assert.vh', 'trw_lane.v', 'trw_alu.v',
           'trw_chan_prod.v', 'trw_chan_port.v', 'trw_sync.v', 'trw_pins.v',
           'trw_pin_unit.v', 'trw_pin_io.v', 'trw_pin_tx.v', 'trw_pin_rx.v',
           'trw_pin_bs.v']
    inputs = ['src/' + name for name in rtl] + [
        'programs/spi_target.trw', 'formal/props/spi_transactions.sv',
        'scripts/formal_spi_transactions.py', 'scripts/formal_channels.py',
        'tools/tripwire_spec.py', 'spec/tripwire.yaml']
    inputs += sorted(str(p.relative_to(ROOT)) for p in (ROOT / 'tools/tripc').rglob('*.py'))
    inputs += sorted(str(p.relative_to(ROOT)) for p in (ROOT / 'tools/tripsim').rglob('*.py'))
    before = {p: sha(ROOT / p) for p in inputs}
    image, report = compile_file(str(ROOT / 'programs/spi_target.trw'))
    if image['connect'] != [['L0.I0', 'U0.rx', 'blocking', 15],
                            ['L0.I1', 'HOST_IN', 'blocking', 15],
                            ['U1.tx', 'L0.O0', 'blocking', 15],
                            ['HOST_OUT', 'L0.O1', 'blocking', 15]]:
        raise ValueError('Review changed SPI wiring')
    if image['own'] != [[16, 1]] or image['routines'] or any(image['sram']):
        raise ValueError('Review changed SPI ownership or routine use')
    source = (ROOT / 'formal/props/spi_transactions.sv').read_text()
    for key, unit in [('RX', 'U0'), ('TX', 'U1')]:
        cfg = sum(int(word, 16) << (16 * n) for n, word in enumerate(image['pin_regs'][unit]))
        source = source.replace('@' + key + '_CFG@', f"352'h{cfg:088x}")
    lane = image['lanes']['L0']
    for name, values, width in [('slots', [int(w, 0) for w in lane['slots']] + [0] * (12-len(lane['slots'])), 14),
                                ('regs', lane['regs'], 4), ('k', lane['k'], 4)]:
        (native / (name + '.hex')).write_text(''.join(f'{w:0{width}x}\n' for w in values))
    for name in rtl:
        shutil.copyfile(ROOT / 'src' / name, native / name)
    (native / 'transactions.sv').write_text(source)
    config = '''[tasks]
safety proof
reachable cover
[options]
proof: mode prove
cover: mode cover
cover: depth 200
[engines]
proof: abc pdr
cover: smtbmc z3
[script]
read -formal -sv -I. @RTL@ transactions.sv
prep -top spi_transactions -flatten
techmap
opt -fast
setundef -anyseq
[files]
@FILES@
transactions.sv
slots.hex
regs.hex
k.hex
'''.replace('@RTL@', ' '.join(n for n in rtl if n.endswith('.v'))).replace('@FILES@', '\n'.join(rtl))
    (native / 'proof.sby').write_text(config)
    results = {'safety': run('proof.sby', native, 'safety', out / 'safety', 'PASS', 'abc pdr')}
    # Only reachability uses a fixed admissible witness schedule. Safety above
    # retains all symbolic payloads/pauses/CS boundary choices, with no assumes.
    cover = out / 'cover_sources'
    shutil.copytree(native, cover, dirs_exist_ok=True)
    text = source
    for old, new in [
        ('(* anyseq *) reg advance, close_cs, mosi;',
         "wire advance=1'b1; wire close_cs=completed[0]; wire mosi=1'b0;"),
        ('(* anyseq *) reg [7:0] next_byte;', "wire [7:0] next_byte=8'hA5;")]:
        if text.count(old) != 1:
            raise ValueError('Changed witness input anchor')
        text = text.replace(old, new)
    (cover / 'transactions.sv').write_text(text)
    results['reachable'] = run('proof.sby', cover, 'reachable', out / 'reachable', 'PASS', 'smtbmc z3')
    if len(results['reachable']['cover_steps']) != 2:
        raise ValueError('Incomplete repeated/CS witnesses')
    for name, file, old, new in [
        ('wrong_bit', 'trw_pin_tx.v', 'wire        bit_o = sreg[bi];', 'wire        bit_o = !sreg[bi];'),
        ('ignore_cs', 'trw_pin_unit.v', '(!c_oe || sel_q)', "1'b1"),
        ('early_sample', 'transactions.sv', 'phase==1 && age>=7', 'phase==1 && age>=0'),
        ('fast_cs_abort', 'transactions.sv',
         'cover(completed==3 && saw_continuous && saw_deselected);',
         '''if (phase>=1 && phase<=3 && abort_byte) begin cs<=1;phase<=4;age<=0;end
            cover(completed==3 && saw_continuous && saw_deselected);''')]:
        fault = out / name
        shutil.copytree(native, fault, dirs_exist_ok=True)
        path = fault / file
        text = path.read_text()
        if text.count(old) != 1:
            raise ValueError('Changed mutation anchor: ' + name)
        if name == 'fast_cs_abort':
            text = text.replace('module spi_transactions(input wire clk);',
                                'module spi_transactions(input wire clk);\n    (* anyseq *) reg abort_byte;')
        path.write_text(text.replace(old, new))
        control = config.replace('proof: mode prove', 'proof: mode bmc\nproof: depth 100').replace('proof: abc pdr', 'proof: smtbmc z3')
        (fault / 'proof.sby').write_text(control)
        results[name] = run('proof.sby', fault, 'safety', out / ('control-' + name), 'FAIL', 'smtbmc z3')
    if before != {p: sha(ROOT / p) for p in inputs}:
        raise ValueError('SPI proof inputs changed during run')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=before, results=results, compiler_report=report,
        pin_registers=image['pin_regs'], native_sources_unchanged=True,
        cover_schedule_restricted=True, safety_inputs_unrestricted=True,
        premises=dict(first_sample_clocks=8, minimum_high_low_clocks=2,
                      tail_clocks=5, interbyte_gap_clocks=5, host_out_always_ready=True,
                      arbitrary_payloads=True, arbitrary_pauses=True,
                      repeated_transactions=True, partial_byte_abort=False),
        scope='Repeated mode-0 bytes, native compiled L0, U0 RX, U1 TX, channels, two-flop pad sync and owner mux. '
              'HOST_OUT always drained, arbitrary payloads and pauses, whole-byte CS boundaries, '
              'at least eight clocks from HOST_IN publication to first sample, high/low >=2 clocks, '
              'five tail plus five interbyte gap clocks. No physical host, analog timing or partial-byte abort/recovery claim.',
        phase4_gate_complete=False), indent=2) + '\n')


if __name__ == '__main__':
    main()
