#!/usr/bin/env python3
"""Check a UART RX completion-spacing lemma at the shipped 115200-baud config.

This is a composition prerequisite, not the complete L5b no-overrun proof.
Synchronized input values are arbitrary; no ideal waveform assumption is used.
"""
import json
from pathlib import Path
import shutil
import sys

from formal_channels import ROOT, run, sha

sys.path.insert(0, str(ROOT / 'tools'))
from tripc.compiler import compile_file


RX_INSTANCE = '''    trw_pin_rx receiver (
        .clk(clk), .rst_n(rst_n), .restart(1'b0), .live(1'b1),
        .rxmode(CFG[`TRW_PC_RXMODE_MSB:`TRW_PC_RXMODE_LSB]),
        .order(CFG[`TRW_PC_ORDER_LSB]), .idle(CFG[`TRW_PC_IDLE_LSB]),
        .autorearm(CFG[`TRW_PC_AUTOREARM_LSB]), .rx_echo(CFG[`TRW_PC_RX_ECHO_LSB]),
        .rx_edge(CFG[`TRW_PC_RX_EDGE_LSB]), .ev_pin(CFG[`TRW_PC_EV_PIN_LSB]),
        .ev_edge(CFG[`TRW_PC_EV_EDGE_MSB:`TRW_PC_EV_EDGE_LSB]),
        .ev_qual(CFG[`TRW_PC_EV_QUAL_MSB:`TRW_PC_EV_QUAL_LSB]),
        .ev_reset(CFG[`TRW_PC_EV_RESET_LSB]),
        .period(CFG[`TRW_PC_PERIOD_MSB:`TRW_PC_PERIOD_LSB]),
        .sampleofs(CFG[`TRW_PC_SAMPLEOFS_MSB:`TRW_PC_SAMPLEOFS_LSB]),
        .presc(CFG[`TRW_PC_PRESC_MSB:`TRW_PC_PRESC_LSB]),
        .nbits(CFG[`TRW_PC_NBITS_MSB:`TRW_PC_NBITS_LSB]),
        .rx_nbits(CFG[`TRW_PC_RX_NBITS_MSB:`TRW_PC_RX_NBITS_LSB]),
        .rx_nbits2(CFG[`TRW_PC_RX_NBITS2_MSB:`TRW_PC_RX_NBITS2_LSB]),
        .a_in(a), .a_prev(a_prev), .b_in(1'b0), .b_rise(1'b0), .b_fall(1'b0),
        .c_in(1'b1), .c_prev(1'b1), .sel(1'b1), .echo(1'b0),
        .rxset(1'b0), .rxset_n(5'd0), .smp(1'b0), .rx_free(1'b1),
        .rx_load(load), .rx_tag(tag), .rx_data(data), .ovr_set(overrun)
    );
'''

HARNESS = '''`include "trw_defs.vh"
module uart_rx_cadence(input wire clk);
    reg initialized = 0;
    always @(posedge clk) initialized <= 1;
    wire rst_n = initialized;
    localparam [`TRW_PC_BITS-1:0] CFG = @CFG@;
    (* anyseq *) reg a;
    reg a_prev = 1;
    always @(posedge clk) a_prev <= a;
    wire load, overrun;
    wire [1:0] tag;
    wire [15:0] data;
''' + RX_INSTANCE + '''    reg [3:0] cooldown = 0;
    reg [1:0] warmup = 0;
    always @(posedge clk) begin
        if (!rst_n) begin cooldown <= 0; warmup <= 0; end
        else begin
            if (warmup != 3) warmup <= warmup + 1'b1;
            if (warmup < 3) assert(!load);
            if (cooldown != 0) cooldown <= cooldown - 1'b1;
            if (load) begin
                assert(cooldown == 0);
                assert(tag == `TRW_TAG_DATA);
                cooldown <= 8;
            end
            assert(!overrun);
        end
    end
endmodule
'''


def main():
    output = ROOT / 'build/formal_uart_rx_cadence'
    output.mkdir(parents=True, exist_ok=True)
    rtl = ['src/trw_pin_rx.v', 'src/trw_defs.vh', 'src/trw_assert.vh']
    inputs = rtl + ['programs/uart.trw', 'spec/tripwire.yaml', 'tools/tripwire_spec.py',
                    'scripts/formal_channels.py', 'scripts/formal_uart_rx_cadence.py']
    for package in ['tripc', 'tripsim']:
        inputs += sorted(str(p.relative_to(ROOT))
                         for p in (ROOT / 'tools' / package).rglob('*.py'))
    before = {name: sha(ROOT / name) for name in inputs}
    image, _ = compile_file(str(ROOT / 'programs/uart.trw'))
    if image['params']['BAUD'] != 115200:
        raise ValueError('Review changed UART baud configuration')
    if image['pins']['U1'] != dict(pin_a=0, rxmode='shift_rx', nbits=10,
                                    period=50_000_000 / 115200, idle=1):
        raise ValueError('Review changed UART receiver declaration')
    words = image['pin_regs']['U1']
    cfg = sum(int(word, 16) << (16 * n) for n, word in enumerate(words))
    if cfg >= (1 << 352):
        raise ValueError('Unexpected nonzero bits above native pin config')
    for name in rtl:
        shutil.copyfile(ROOT / name, output / Path(name).name)
    (output / 'uart_cadence.sv').write_text(HARNESS.replace('@CFG@', f"352'h{cfg:088x}"))
    (output / 'proof.sby').write_text('''[tasks]
safety
[options]
mode prove
[engines]
abc pdr
[script]
read -formal -sv -I. trw_pin_rx.v uart_cadence.sv
prep -top uart_rx_cadence -flatten
techmap
opt -fast
setundef -anyseq
[files]
trw_pin_rx.v
trw_defs.vh
trw_assert.vh
uart_cadence.sv
''')
    result = run('proof.sby', output, 'safety', output / 'safety', 'PASS', 'abc pdr')
    mutant = output / 'publish_every_clock'
    mutant.mkdir(exist_ok=True)
    for name in rtl:
        shutil.copyfile(ROOT / name, mutant / Path(name).name)
    rx_path = mutant / 'trw_pin_rx.v'
    rx_text = rx_path.read_text()
    anchor = 'assign rx_load = live && want && rx_free;'
    if rx_text.count(anchor) != 1:
        raise ValueError('Changed cadence fault-control anchor')
    rx_path.write_text(rx_text.replace(anchor, 'assign rx_load = live && rx_free;'))
    shutil.copyfile(output / 'uart_cadence.sv', mutant / 'uart_cadence.sv')
    config = (output / 'proof.sby').read_text().replace('mode prove', 'mode bmc\ndepth 16')
    (mutant / 'proof.sby').write_text(config.replace('abc pdr', 'smtbmc z3'))
    control = run('proof.sby', mutant, 'safety', output / 'mutation', 'FAIL', 'smtbmc z3')
    if before != {name: sha(ROOT / name) for name in inputs}:
        raise ValueError('Cadence proof inputs changed during run')
    receipt = dict(scope='Native U1 RX completion spacing >= nine clocks at the '
                        'compiled UART 115200-baud configuration. Always selected, '
                        'no restart/TX commands/echo, producer always free; arbitrary '
                        'synchronized A values. Not waveform/data correctness or '
                        'composed no-overrun; no reachability cover in this runner.',
                   source_sha256=before, pin_registers=words, result=result,
                   quiet_reset_clocks=3,
                   mutation_control=control,
                   phase4_gate_complete=False)
    (output / 'result.json').write_text(json.dumps(receipt, indent=2)+'\n')


if __name__ == '__main__':
    main()
