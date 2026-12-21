"""Prove compiled 8E1 receive cadence and full-fabric service."""

import json
from pathlib import Path
import shutil
import sys

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint
from formal_uart_fabric_service import FABRIC
from formal_uart_program_service import HARNESS
from formal_uart_rx_cadence import HARNESS as CADENCE

sys.path.insert(0, str(ROOT / 'tools'))
from tripc.compiler import compile_file
from tripc.response import compiled_image_hash
import tripwire_spec as S


def adapt_fabric(image):
    lane = image['lanes']['L1']
    constants = sum(value << (16 * i) for i, value in enumerate(lane['k']))
    wiring = FABRIC.replace('@RX_SEL@', str(S.LEGAL_SOURCES['L1.I0'].index('U1.rx')))
    wiring = wiring.replace('@HOST_SEL@', str(S.LEGAL_SOURCES['HOST_OUT'].index('L1.O1')))
    for before, after in (
        ("{3'd0,valid,2'd0,rx_valid,1'b0}", "{1'b0,valid,4'd0,rx_valid,1'b0}"),
        ("{3'd0,seq,2'd0,rx_seq,1'b0}", "{1'b0,seq,4'd0,rx_seq,1'b0}"),
        ("{3'd0,loads,2'd0,rx_load,1'b0}", "{1'b0,loads,4'd0,rx_load,1'b0}"),
        ("{54'd0,tokens,36'd0,rx_token,18'd0}", "{18'd0,tokens,72'd0,rx_token,18'd0}"),
        ("{host_read,6'd0,take}", "{host_read,4'd0,take,2'd0}"),
        ('favailable[1]', 'favailable[2]'), ('fh[35:18]', 'fh[53:36]'),
        ("boot==1?9'd2", "boot==1?9'd4"),
    ):
        wiring = replace_once(wiring, before, after)
    wiring = wiring.replace('released[5]', 'released[7]')
    start = HARNESS.index('    trw_chan_prod producer (')
    end = HARNESS.index('    trw_lane dut (', start)
    source = HARNESS[:start] + wiring + '\n' + HARNESS[end:]
    for before, after in (
        ('wire running = boot >= 2;', 'wire running = boot >= 3;'),
        (".out_all_taken(2'b11)", '.out_all_taken(released[7:6])'),
        (".k(64'h0000000002000201)", f".k(64'h{constants:016x})"),
        (".host_wdata(16'h0200)", ".host_wdata(16'h0000)"),
        (".in_avail({pending,1'b0}), .in_head({token,18'd0})",
         ".in_avail({1'b0,pending}), .in_head({18'd0,token})"),
        ('assume(!arrival || cooldown == 0);',
         'assume(!arrival || (cooldown == 0 && raw_frame[15:11] == 0));'),
        ('assert(!owed || age < 6);', 'assert(!owed || age < 8);'),
        ("(received & 16'h0201) == 16'h0200", "((received & 16'h0401) == 16'h0400) && (^received[10:0])"),
        ("received == 16'h034A", "received == 16'h0400"),
        ("received == 16'h014A", "received == 16'h0600"),
    ):
        source = replace_once(source, before, after)
    return source


def main():
    out = ROOT / 'build/formal-uart-even-parity-service'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    fabric_source = ROOT / 'scripts/formal_uart_fabric_service.py'
    cadence_source = ROOT / 'scripts/formal_uart_rx_cadence.py'
    firmware = ROOT / 'programs/uart_even_parity.trw'
    rtl = ['trw_lane.v', 'trw_alu.v', 'trw_fabric.v', 'trw_chan_prod.v', 'trw_chan_port.v',
           'trw_defs.vh', 'trw_assert.vh', 'trw_pin_rx.v']
    paths = [ROOT / 'src' / name for name in rtl]
    paths += [firmware, fabric_source, cadence_source, Path(__file__).resolve(),
              ROOT / 'scripts/formal_channels.py', ROOT / 'scripts/formal_task_checkpoint.py',
              ROOT / 'scripts/formal_i2c_prefix_composition.py', ROOT / 'scripts/formal_uart_program_service.py',
              ROOT / 'scripts/formal_pin_rx.py', ROOT / 'tools/tripwire_spec.py', ROOT / 'spec/tripwire.yaml']
    for package in ('tripc', 'tripsim'):
        paths += sorted((ROOT / 'tools' / package).rglob('*.py'))
    stamp = {str(path.relative_to(ROOT)): sha(path) for path in paths}
    image, report = compile_file(firmware)
    expected = [['L0.I0', 'HOST_IN', 'blocking', 15], ['U0.tx', 'L0.O0', 'blocking', 15],
                ['L1.I0', 'U1.rx', 'blocking', 15], ['HOST_OUT', 'L1.O1', 'blocking', 15]]
    if (image['connect'] != expected or image['routines'] or image['params']['BAUD'] != 115200 or
            image['lanes']['L1']['regs'] != [0, 0, 0, 0]):
        raise ValueError('Changed 8E1 receive entry or topology')
    for name in rtl:
        shutil.copyfile(ROOT / 'src' / name, native / name)
    lane_slots = image['lanes']['L1']['slots']
    (native / 'slots.hex').write_text(''.join(f'{int(w,0):014x}\n' for w in lane_slots) +
                                      '0\n' * (12-len(lane_slots)))
    (native / 'service.sv').write_text(adapt_fabric(image))
    config = fabric_source.read_text().split("(out/'proof.sby').write_text('''", 1)[1].split("'''+", 1)[0]
    (native / 'service.sby').write_text(config + '\n'.join(rtl) + '\nservice.sv\nslots.hex\n')

    if image['pins']['U1'] != dict(pin_a=0, rxmode='shift_rx', nbits=11,
                                    period=50_000_000 / 115200, idle=1):
        raise ValueError('Review changed 8E1 receiver declaration')
    rx = native / 'trw_pin_rx.v'
    rx.write_text(replace_once(rx.read_text(), '\nendmodule', '''
    always @(posedge clk) if(rst_n) begin
        assert(fc<11);
        assert(fw[15:11]==0);
    end
endmodule'''))
    words = image['pin_regs']['U1']
    cfg = sum(int(word, 16) << (16 * i) for i, word in enumerate(words))
    cadence = CADENCE.replace('@CFG@', f"352'h{cfg:088x}")
    cadence = replace_once(cadence, 'assert(tag == `TRW_TAG_DATA);',
                           'assert(tag == `TRW_TAG_DATA && data[15:11]==0);')
    (native / 'uart_cadence.sv').write_text(cadence)
    config = cadence_source.read_text().split("(output / 'proof.sby').write_text('''", 1)[1].split("'''", 1)[0]
    (native / 'cadence.sby').write_text(config)
    proofs = {}
    for proof, config, task, engine in (
        ('cadence', 'cadence', 'safety', 'abc pdr'),
        ('service', 'service', 'safety', 'abc pdr'),
        ('service_reachability', 'service', 'reachable', 'smtbmc z3'),
    ):
        proofs[proof] = run_checkpoint(f'{config}.sby', native, task, out / proof,
                                       'PASS', engine, timeout_seconds=300)
    if len(proofs['service_reachability']['cover_steps']) != 3:
        raise ValueError('Required DATA, parity ERR and host-stall covers are missing')
    if any(sha(ROOT / path) != digest for path, digest in stamp.items()):
        raise ValueError('8E1 proof input changed')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proofs=proofs, pin_registers=words, compiler_report=report,
        compiled_image_sha256=compiled_image_hash(image), phase4_gate_complete=False,
        scope='115200-baud 8E1 receive-only. Native free RX produces at least nine clocks '
              'apart with three quiet startup clocks, 11-bit raw frames and no intrinsic '
              'overrun. Full fabric and compiled L1 accept every arrival under registered '
              'host drain before the next frame, and return correct DATA or raw ERR within '
              'eight observer clocks. Composes with the existing native RX admission contract.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
