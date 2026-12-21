"""Prove that the shipped U0 keeps SDA released after a guard drop."""

import json
from pathlib import Path
import shutil

from formal_channels import ROOT, sha
from formal_task_checkpoint import run_checkpoint
from tripc.compiler import compile_file


SOURCES = (
    'trw_pin_unit.v', 'trw_pin_tx.v', 'trw_pin_rx.v', 'trw_pin_bs.v',
    'trw_pin_io.v', 'trw_defs.vh', 'trw_assert.vh',
)


def main():
    program = ROOT / 'programs/i2c_target_eeprom_guard.trw'
    report = ROOT / 'docs/reports/phase4_i2c_controller_pause.json'
    stamp = dict(json.loads(report.read_text())['source_sha256'])
    for path in (program, report, Path(__file__).resolve(),
                 *(ROOT / 'src' / name for name in SOURCES)):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native wire dependencies changed')
    image, _ = compile_file(program)
    config = sum(int(word, 16) << (16*i) for i, word in enumerate(image['pin_regs']['U0']))

    out = ROOT / 'build/formal-i2c-wire-guard-release'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    for name in SOURCES:
        shutil.copyfile(ROOT / 'src' / name, native / name)
    (native / 'release.sv').write_text(f'''
`include "trw_defs.vh"
module wire_guard_release(input wire clk);
    (* anyseq *) reg guard, scl, sda, offer, restart;
    (* anyseq *) reg [15:0] data;
    reg active=0, previous_guard=0, silent=0, drove_low=0, offered=0;
    wire drop=previous_guard && !guard;
    wire target_oe, target_out, take;
    always @(posedge clk) begin
        active<=1;
        previous_guard<=active && guard;
        if(active && drop) silent<=1;
        if(active && target_oe) drove_low<=1;
        if(active && offer) offered<=1;
        if(active && !offered && !offer) assert(!target_oe);
        if(active && silent) begin
            assert(!target_oe);
            assert(!take);
        end
        cover(active && drove_low && silent && guard && !target_oe);
    end

    trw_pin_unit #(.FULL(1), .USE_MERGED_LEVEL(1), .USE_LEVEL_CACHE(1),
                  .USE_SAMPLE_DELTA(1), .USE_BITSYNC_ACTIVE(1)) receiver (
        .clk(clk), .rst_n(active), .restart(restart), .live(active),
        .idle_next(1'b1), .cfg(352'h{config:088x}), .sample_delta(25'd0),
        .carrier_active(1'b0), .bitsync_active(1'b0), .bitsync_next(1'b0),
        .pads({{6'd0,scl,sda,guard,15'd0}}),
        .tx_avail(offer && !silent && !drop), .tx_tag(`TRW_TAG_DATA), .tx_data(data),
        .tx_take(take), .rx_free(1'b1), .rx_load(), .rx_tag(), .rx_data(),
        .a_out(target_out), .a_oe(target_oe), .n_out(), .n_oe(), .late(), .overrun(),
        .clr_late(1'b0), .clr_overrun(1'b0)
    );
endmodule
'''.lstrip())
    (native / 'proof.sby').write_text('''[tasks]
safety
reachable
[options]
safety: mode prove
reachable: mode cover
reachable: depth 35
[engines]
safety: abc pdr
reachable: smtbmc z3
[script]
read -formal -sv ''' + ' '.join(name for name in SOURCES if name.endswith('.v')) + ''' release.sv
prep -top wire_guard_release
[files]
''' + '\n'.join((*SOURCES, 'release.sv')) + '\n')
    proofs = {}
    for task, engine in (('reachable', 'smtbmc z3'), ('safety', 'abc pdr')):
        proofs[task] = run_checkpoint('proof.sby', native, task, out / task,
                                      'PASS', engine, timeout_seconds=180)
    if not proofs['reachable']['witnesses_sha256']:
        raise ValueError('Expected a drive, guard drop and reselect witness')
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native wire dependencies changed during the proof')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proofs=proofs, phase4_gate_complete=False,
        scope='Actual compiled U0 digital drive release before the first offer and '
              'after a guard drop. Arbitrary DATA offers before '
              'guard drops and no offer at or after the falling select. Applies '
              'through later guard reselects and arbitrary SCL/SDA activity.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
