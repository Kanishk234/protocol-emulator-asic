#!/usr/bin/env python3
"""Prove conditional linked-TX ACK setup/hold at the declared I2C profiles.

This checks the native transmitter with a ready one-bit command before the
response edge. It does not establish the firmware's command-delivery premises.
"""
import json
from pathlib import Path
import shutil
import sys

from formal_channels import ROOT, run, sha

sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'scripts/ci'))
from tripc.compiler import compile_file
import tripwire_spec as S
from ack_cover_trace import check_minimum_edges


HARNESS = '''`include "trw_defs.vh"
module i2c_ack_hold(input wire clk, output wire scl);
    reg [1:0] boot = 0;
    always @(posedge clk) if (boot != 3) boot <= boot + 1'b1;
    wire rst_n = boot != 0;
    wire running = boot >= 2;
    localparam [`TRW_PC_BITS-1:0] CFG = @CFG@;
    (* anyconst *) reg ack;
    (* anyconst *) reg [3:0] command_delay;
    (* anyseq *) reg advance;
    reg [1:0] phase = 0;
    reg [7:0] age = 0;
    assign scl = phase == 0 || phase == 2;
    wire synced_scl;
    reg previous_scl = 1;
    trw_sync #(.W(1)) sync_scl(.clk(clk), .d(scl), .q(synced_scl));
    always @(posedge clk) previous_scl <= synced_scl;
    wire rise = synced_scl && !previous_scl;
    wire fall = !synced_scl && previous_scl;
    wire take, level, oe, late;
    reg sent = 0;
    wire command_available=running && phase==0 && age>=command_delay && !sent;
    wire low = oe && !level;
    wire desired = ack ? low : !low;
    reg [7:0] stable_age = 0;
    trw_pin_tx #(.FULL(1), .USE_LEVEL_CACHE(1)) dut (
        .clk(clk), .rst_n(rst_n), .restart(1'b0), .live(running),
        .txmode(CFG[`TRW_PC_TXMODE_MSB:`TRW_PC_TXMODE_LSB]),
        .order(CFG[`TRW_PC_ORDER_LSB]), .idle(CFG[`TRW_PC_IDLE_LSB]), .idle_next(1'b1),
        .tx_lentok(CFG[`TRW_PC_TX_LENTOK_LSB]),
        .tx_preload(CFG[`TRW_PC_TX_PRELOAD_LSB]), .stretch(1'b0),
        .tx_edge(CFG[`TRW_PC_TX_EDGE_MSB:`TRW_PC_TX_EDGE_LSB]),
        .period(CFG[`TRW_PC_PERIOD_MSB:`TRW_PC_PERIOD_LSB]),
        .presc(CFG[`TRW_PC_PRESC_MSB:`TRW_PC_PRESC_LSB]),
        .nbits(CFG[`TRW_PC_NBITS_MSB:`TRW_PC_NBITS_LSB]),
        .sym0_t1(12'd0), .sym0_first(1'b0), .sym0_t2(12'd0),
        .sym1_t1(12'd0), .sym1_first(1'b0), .sym1_t2(12'd0),
        .carrier(24'd0), .carrier_active(1'b0),
        .a_in(1'b1), .b_rise(rise), .b_fall(fall), .sel(1'b1), .sel_fall(1'b0),
        .tx_avail(command_available), .tx_tag(`TRW_TAG_DATA),
        .tx_data({15'd0,!ack}), .tx_take(take), .lvl(level), .oe(oe), .echo(),
        .rxset(), .rxset_n(), .smp(), .lvl_next(), .late_set(late)
    );
    always @(posedge clk) begin
        assume(command_delay<=8);
        if (!running) begin
            phase <= 0; age <= 0; sent <= 0; stable_age <= 0;
        end else begin
            if (take) begin assert(!sent); sent <= 1; end
            assert(!late);
            if (desired) begin
                if (stable_age != 255) stable_age <= stable_age + 1'b1;
            end else stable_age <= 0;
            if (age != 255) age <= age + 1'b1;
            if (phase != 3 && advance && age >= (phase == 1 ? @LOW@-1 : @HIGH@-1)) begin
                if (phase == 0) assert(sent);
                if (phase == 1) begin
                    assert(desired);
                    assert(stable_age >= @SETUP@);
                end
                phase <= phase + 1'b1;
                age <= 0;
            end
            if (phase == 0) assert(!low);
            if (phase == 2) assert(desired);
            if (phase == 3 && age >= 5) assert(!low);
            cover(phase == 3 && age >= 5 && ack && command_delay==8);
            cover(phase == 3 && age >= 5 && !ack && command_delay==8);
        end
    end
endmodule
'''


def main():
    output = ROOT / 'build/formal_i2c_ack_hold'
    output.mkdir(parents=True, exist_ok=True)
    rtl = ['src/trw_pin_tx.v', 'src/trw_sync.v', 'src/trw_defs.vh', 'src/trw_assert.vh']
    budget_path = 'programs/analysis/i2c_memory_linked_budget.json'
    inputs = rtl + [budget_path, 'programs/i2c_target_eeprom_guard.trw',
                    'tools/tripwire_spec.py', 'spec/tripwire.yaml',
                    'scripts/formal_channels.py', 'scripts/formal_i2c_ack_hold.py',
                    'scripts/ci/ack_cover_trace.py']
    for package in ['tripc', 'tripsim']:
        inputs += sorted(str(p.relative_to(ROOT))
                         for p in (ROOT / 'tools' / package).rglob('*.py'))
    before = {name: sha(ROOT / name) for name in inputs}
    image, _ = compile_file(str(ROOT / 'programs/i2c_target_eeprom_guard.trw'))
    pin = image['pins']['U0']
    if any(pin.get(k) != v for k, v in dict(txmode='shift', tx_edge='fall',
            tx_lentok=True, order='msb', od=True, idle=1).items()):
        raise ValueError('Review changed I2C ACK transmitter declaration')
    words = image['pin_regs']['U0']
    cfg = sum(int(word, 16) << (16*n) for n, word in enumerate(words))
    if cfg >= 1 << 352:
        raise ValueError('Unexpected pin config width')
    for field in ['tx_preload', 'stretch', 'carrier']:
        bit, width, _ = S.PIN_CFG_FIELDS[field]
        if (cfg >> bit) & ((1 << width)-1):
            raise ValueError('Review changed ACK transmitter premise: ' + field)
    profiles = json.loads((ROOT / budget_path).read_text())['profiles']
    expected = {
        'fast_at_20ns': dict(response_edge_min=30, sample_edge_min=65, required_setup=5),
        'fast_plus_at_20ns': dict(response_edge_min=13, sample_edge_min=25, required_setup=3),
    }
    if any(profiles[name] != values for name, values in expected.items()):
        raise ValueError('Review changed I2C timing requirements')
    results = {}
    for name in ['fast_at_20ns', 'fast_plus_at_20ns']:
        p = profiles[name]
        folder = output / name
        folder.mkdir(exist_ok=True)
        for source in rtl:
            shutil.copyfile(ROOT / source, folder / Path(source).name)
        harness = HARNESS.replace('@CFG@', f"352'h{cfg:088x}")
        for key, value in [('@HIGH@', p['response_edge_min']),
                           ('@LOW@', p['sample_edge_min']), ('@SETUP@', p['required_setup'])]:
            harness = harness.replace(key, str(value))
        (folder / 'ack_hold.sv').write_text(harness)
        depth = 2*p['response_edge_min'] + p['sample_edge_min'] + 32
        config = f'''[tasks]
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
read -formal -sv -I. trw_pin_tx.v trw_sync.v ack_hold.sv
prep -top i2c_ack_hold -flatten
techmap
opt -fast
setundef -anyseq
[files]
trw_pin_tx.v
trw_sync.v
trw_defs.vh
trw_assert.vh
ack_hold.sv
'''
        (folder / 'proof.sby').write_text(config)
        results[name] = dict(profile=p)
        for task, engine in [('safety', 'abc pdr'), ('reachable', 'smtbmc z3')]:
            results[name][task] = run('proof.sby', folder, task,
                output / (name+'-'+task), 'PASS', engine)
        witnesses=sorted((output/(name+'-reachable')).rglob('*.vcd'))
        if len(witnesses)!=2:raise ValueError('Expected ACK and NACK cover traces')
        results[name]['external_scl_witnesses']=[check_minimum_edges(path.read_text(),
            high=p['response_edge_min'],low=p['sample_edge_min']) for path in witnesses]
    controls = {}
    base = output / 'fast_plus_at_20ns'
    mutations = {
        'release_during_high': (
            '(!lk_pre && lk_edge && (rem == 5\'d0) && lk_ret)',
            '(!lk_pre && (lk_edge || b_rise) && (rem == 5\'d0) && lk_ret)'),
        'suppress_ack': ('wire        bit_o = sreg[bi];', "wire        bit_o = 1'b1;"),
    }
    for name, (old, new) in mutations.items():
        folder = output / name
        folder.mkdir(exist_ok=True)
        for source in rtl:
            shutil.copyfile(ROOT / source, folder / Path(source).name)
        shutil.copyfile(base / 'ack_hold.sv', folder / 'ack_hold.sv')
        path = folder / 'trw_pin_tx.v'
        text = path.read_text()
        if text.count(old) != 1:
            raise ValueError('Changed ACK fault-control anchor: ' + name)
        path.write_text(text.replace(old, new))
        config = (base / 'proof.sby').read_text()
        config = config.replace('proof: mode prove', 'proof: mode bmc\nproof: depth 90')
        config = config.replace('proof: abc pdr', 'proof: smtbmc z3')
        (folder / 'proof.sby').write_text(config)
        controls[name] = run('proof.sby', folder, 'safety', output / (name+'-control'),
                             'FAIL', 'smtbmc z3')
    if before != {name: sha(ROOT / name) for name in inputs}:
        raise ValueError('ACK hold proof inputs changed')
    receipt = dict(scope='Conditional native linked TX ACK/NACK setup and hold, '
        'including native two-flop SCL synchronizer. One one-bit DATA command '
        'visible by eight clocks into the preceding high phase, idle selected/enabled '
        'TX, no competing commands or restart. Covers use the latest allowed command. '
        'Open-drain target drive intent only; no analog rise/pad delay. '
        'Lane, RX, guard and memory delivery premises remain unproved here.',
        source_sha256=before, pin_registers=words, results=results, controls=controls,
        phase4_gate_complete=False)
    (output / 'result.json').write_text(json.dumps(receipt, indent=2)+'\n')


if __name__ == '__main__':
    main()
