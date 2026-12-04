#!/usr/bin/env python3
"""First UART program lemma: service valid RX tokens on the actual lane RTL."""

import json
from pathlib import Path
import shutil
import sys

from formal_channels import ROOT, run, sha

sys.path.insert(0, str(ROOT / 'tools'))
from tripc.compiler import compile_file
import tripwire_spec as S


HARNESS = '''`include "trw_defs.vh"
module uart_program_service(input wire clk);
    reg [1:0] boot = 0;
    always @(posedge clk) if (boot != 3) boot <= boot + 1'b1;
    wire rst_n = boot != 0;
    wire running = boot >= 2;
    reg [`TRW_SLOT_BITS-1:0] image [0:11];
    initial $readmemh("slots.hex", image);
    wire [12*`TRW_SLOT_BITS-1:0] slots;
    genvar i;
    generate for (i=0; i<12; i=i+1) begin
        assign slots[i*`TRW_SLOT_BITS +: `TRW_SLOT_BITS] = image[i];
    end endgenerate

    (* anyseq *) reg arrival;
    (* anyseq *) reg [15:0] raw_frame;
    wire pending;
    wire [17:0] token;
    wire rx_free, rx_load, rx_valid, rx_seq, rx_last_seq, rx_blocking;
    wire [17:0] rx_token;
    reg [3:0] cooldown = 0;
    reg [3:0] age = 0;
    reg owed = 0;
    reg [15:0] received;
    wire [1:0] take, loads, valid;
    wire [35:0] tokens;
    wire mem_en;
    wire [1:0] seq;
    reg check_output = 0;
    reg [17:0] expected;
    reg [1:0] delivered = 0;

    trw_chan_prod producer (
        .clk(clk), .rst_n(rst_n), .load_req(running && arrival),
        .tok_in({`TRW_TAG_DATA,raw_frame}),
        .all_taken(!rx_blocking || rx_last_seq == rx_seq),
        .free(rx_free), .load(rx_load), .valid(rx_valid), .seq(rx_seq), .tok(rx_token)
    );
    trw_chan_port #(.N(1)) consumer (
        .clk(clk), .rst_n(rst_n), .cfg_we(boot == 1),
        .cfg_en(1'b1), .cfg_tap(1'b0), .cfg_sel(4'd0), .cfg_accept(4'b0001),
        .clr_dropped(1'b0), .src_valid(rx_valid), .src_seq(rx_seq),
        .src_load(rx_load), .src_tok(rx_token), .take(take[1]),
        .avail(pending), .head(token), .en(), .tap(), .sel(), .accept(),
        .blocking(rx_blocking), .last_seq(rx_last_seq), .dropped()
    );

    trw_lane dut (
        .clk(clk), .rst_n(rst_n), .run(running), .step(1'b0),
        .slots(slots), .k(64'h0000000002000201), .time_now(16'd0),
        .in_avail({pending,1'b0}), .in_head({token,18'd0}), .in_take(take),
        .out_all_taken(2'b11), .out_valid(valid), .out_seq(seq),
        .out_tok(tokens), .out_load(loads), .my_slot(1'b0), .mem_rdata(16'd0),
        .mem_en(mem_en), .mem_we(), .mem_addr(), .mem_wdata(),
        .host_we(boot == 1), .host_sel(3'd1), .host_wdata(16'h0200),
        .dbg_regs(), .dbg_state(), .dbg_flags(), .dbg_pend(),
        .dbg_rpc(), .dbg_rir_valid(), .dbg_rir(), .dbg_rz()
    );

    always @(posedge clk) begin
        check_output <= running && loads[1];
        if (!running) begin
            cooldown <= 0; age <= 0; owed <= 0; delivered <= 0;
        end else begin
            assume(!arrival || cooldown == 0);
            if (cooldown != 0) cooldown <= cooldown - 1'b1;
            if (owed) age <= age + 1'b1;
            if (arrival) begin
                assert(!pending && !owed);
                assert(rx_free && rx_load);
                received <= raw_frame;
                cooldown <= 8;
                age <= 0;
                owed <= 1;
            end
            assert(!owed || age < 6);
            assert(!mem_en && !loads[0]);
            if (loads[1]) begin
                assert(owed);
                owed <= 0;
                expected <= (received & 16'h0201) == 16'h0200
                    ? {`TRW_TAG_DATA,8'd0,received[8:1]}
                    : {`TRW_TAG_ERR,received};
            end
            if (check_output) begin
                assert(valid[1]);
                assert(tokens[35:18] == expected);
                if (delivered != 3) delivered <= delivered + 1'b1;
            end
            cover(check_output && received == 16'h034A && delivered >= 1);
            cover(check_output && received == 16'h014A && delivered >= 1);
        end
    end
endmodule
'''


def main():
    output = ROOT / 'build/formal_uart_program_service'
    output.mkdir(parents=True, exist_ok=True)
    rtl_inputs = ['src/trw_lane.v', 'src/trw_alu.v', 'src/trw_defs.vh', 'src/trw_assert.vh',
                  'src/trw_chan_prod.v', 'src/trw_chan_port.v']
    inputs = rtl_inputs + ['programs/uart.trw', 'tools/tripwire_spec.py',
                           'spec/tripwire.yaml', 'scripts/formal_channels.py',
                           'scripts/formal_uart_program_service.py']
    for package in ['tripc', 'tripsim']:
        inputs += sorted(str(path.relative_to(ROOT))
                         for path in (ROOT / 'tools' / package).rglob('*.py'))
    before = {name: sha(ROOT / name) for name in inputs}
    image, report = compile_file(str(ROOT / 'programs/uart.trw'))
    expected_connections = [
        ['L0.I0', 'HOST_IN', 'blocking', 15],
        ['L0.I1', 'U1.rx', 'blocking', 15],
        ['U0.tx', 'L0.O0', 'blocking', 15],
        ['HOST_OUT', 'L0.O1', 'blocking', 15],
    ]
    if image['connect'] != expected_connections:
        raise ValueError('Review changed UART subscriptions or acceptance masks')
    lane = image['lanes']['L0']
    if (set(image['lanes']) != {'L0'} or image['routines'] or
            lane['regs'] != [0, 512, 0, 0] or lane['k'] != [513, 512, 0, 0]):
        raise ValueError('Review changed UART image and initialization')
    words = [int(word, 0) for word in lane['slots']]
    if len(words) != 4:
        raise ValueError('Review changed UART instruction inventory')
    results = {}
    for variant in ['native', 'lost_dequeue']:
        folder = output / variant
        folder.mkdir(parents=True, exist_ok=True)
        for name in rtl_inputs:
            shutil.copyfile(ROOT / name, folder / Path(name).name)
        selected = list(words)
        if variant == 'lost_dequeue':
            bit, width = S.SLOT_FIELDS['DQ']
            if width != 1: raise ValueError('Changed dequeue encoding')
            selected[2] &= ~(1 << bit)
            selected[3] &= ~(1 << bit)
        (folder / 'slots.hex').write_text(''.join(f'{w:014x}\n' for w in selected+[0]*8))
        (folder / 'uart_service.sv').write_text(HARNESS)
        config = '''[tasks]
safety proof
reachable cover
[options]
proof: mode prove
cover: mode cover
cover: depth 24
[engines]
proof: abc pdr
cover: smtbmc z3
[script]
read -formal -sv -I. trw_lane.v trw_alu.v trw_chan_prod.v trw_chan_port.v uart_service.sv
prep -top uart_program_service -flatten
techmap
opt -fast
setundef -anyseq
[files]
trw_lane.v
trw_alu.v
trw_defs.vh
trw_assert.vh
trw_chan_prod.v
trw_chan_port.v
uart_service.sv
slots.hex
'''
        (folder / 'proof.sby').write_text(config)
        expected = 'PASS' if variant == 'native' else 'FAIL'
        engine = 'abc pdr'
        if variant == 'lost_dequeue':
            # Keep the native proof unbounded. Use SMT BMC for this bounded
            # negative control so the installed ABC witness converter is not
            # needed to produce its required concrete counterexample.
            config = config.replace('proof: mode prove', 'proof: mode bmc\nproof: depth 16')
            config = config.replace('proof: abc pdr', 'proof: smtbmc z3')
            (folder / 'proof.sby').write_text(config)
            engine = 'smtbmc z3'
        results[variant] = run('proof.sby', folder, 'safety', output / (variant+'-safety'), expected, engine)
        if variant == 'native':
            results['reachable'] = run('proof.sby', folder, 'reachable', output / 'reachable', 'PASS', 'smtbmc z3')
    if before != {name: sha(ROOT / name) for name in inputs}:
        raise ValueError('UART proof inputs changed')
    row = dict(scope='Actual compiled UART L0 plus native producer/consumer service lemma: '
                     'arbitrary DATA-tagged raw frame words through the blocking channel to I1, '
                     'no HOST_IN/TX traffic, host output always ready, arrivals separated by '
                     'at least nine clocks. Correct DATA byte or raw ERR frame and service within six clocks; '
                     'not the complete UART RX pin path or Phase4 L5b acceptance.',
               source_sha256=before, image=image, compiler_report=report,
               results=results, phase4_gate_complete=False, runner_sha256=sha(__file__))
    (output / 'result.json').write_text(json.dumps(row, indent=2)+'\n')


if __name__ == '__main__':
    main()
