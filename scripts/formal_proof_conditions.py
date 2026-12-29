#!/usr/bin/env python3
"""The proofs of the lanes and pin units take some things for granted about the rest of the chip. This proves those things.

formal/props/proof_conditions.vh is put into a copy of trw_chip.v, with the real settings store, slot store, host decoder,
channels, pad owners, memory wrapper and top module, and a clock with two halves, because the stores are latches.
formal/props/chip_stand_ins.v takes the place of the host's SPI, the lanes, the memory macro and the pin units. They do anything that they could do, in any order, for any length of time. Proven:
  - each write of the host reaches the part of the chip that the table in section 9 names, and nothing else: settings, slots,
    lane registers, connections, pad owners, HOST_IN, RUN, STEP and the flags. What was written last is what the unit or lane
    sees one clock later, bit by bit,
  - what the host reads comes from the right part,
  - settings change only in a clock with a restart of the unit, or during a reset, and only a settings write restarts it,
  - values worked out in advance (carrier on, bit-sync mode on, SAMPLEOFS - PERIOD, IDLE of the next clock) are right,
  - over a normal connection, a unit never gets tokens in two clocks in a row,
  - a unit or lane gets the last token of the sender that its connection names (table in section 4.6),
  - the units see input pads two clocks later and output pads at once, and each output pad shows its owner's pin and nothing else,
  - every lane sees the same clock counter, lanes and host have their turns at the SRAM, and every other wire of trw_chip.v
    between the parts goes where it should, in both directions. U0 is the full unit, and U1 has the answer fence.
And for a pin unit alone: a write to its settings clears everything that a reset clears (every register gets the same new value,
from any state). So a proof that begins with a reset also holds after the settings were changed.
Then one mistake at a time is planted in the real sources, and the solver must find each one.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
import shutil
import subprocess
import sys
import time

from formal_channels import ROOT, sha
from reference_proof import SOLVER, edit

FILES = ['trw_chip.v', 'trw_host.v', 'trw_sync.v', 'trw_fabric.v', 'trw_chan_port.v', 'trw_chan_prod.v', 'trw_slots.v', 'trw_pin_cfg.v',
         'trw_pins.v', 'trw_sram.v', 'tt_um_tripwire.v', 'trw_defs.vh', 'trw_assert.vh']
PROPS = ['proof_conditions.vh', 'chip_stand_ins.v']
PLACES = [('trw_chip.v', '    localparam NL  = `TRW_LANES;'), ('trw_chip.v', "    wire _unused = &{1'b0, ena,"),
          ('trw_chip.v', '            assign pin_a[5*u +: 5] = cfg['),
          ('trw_chip.v', '            assign p_valid[P_L+2*k +: 2]       = ov;'), ('trw_chan_port.v', '    wire present  = en && s_valid')]
TOLD = [('            wire        restart, rx_load, rx_free;', '            wire [428:0] z_told; wire [31:0] z_says;\n'), ('                .late (late[u]),', '.z_told(z_told), .z_says(z_says),'),
        ('            wire [1:0]  ov, os;', '            wire [794:0] z_told; wire [70:0] z_says;\n'), ('                .dbg_regs (regs),', '.z_told(z_told), .z_says(z_says), .z_shows(z_shows[102*k +: 102]),'),
        ('        .pad_out (pad_out), .pad_oe (pad_oe)\n', '.z_told(z_owners),'),
        ('        .run (run), .step (step), .live (live), .time_now (tnow),', '.z_bus(z_bus), .z_reads(z_reads),'),
        ('        .take (take), .avail (avail), .head (head),', '.z_told(z_fab),'), ('        .clk (clk), .rst_n (rst_n), .en (s_en)', '.z_told(z_mem), .z_says(z_memsays),')]
SBY = """[options]
mode {mode}
depth {depth}
multiclock on
[engines]
smtbmc {solver}
[script]
read_verilog -formal -sv chip_stand_ins.v {verilog}
prep -top z_top
flatten
opt -fast
[files]
chip_stand_ins.v
{files}
"""
C, G, S, P, H = 'trw_chip.v', 'trw_pin_cfg.v', 'trw_slots.v', 'trw_chan_port.v', 'trw_chan_prod.v'
HOST = 'trw_host.v'
TOP = 'tt_um_tripwire.v'
MISTAKES = {
    'IDLE of the next clock ignores a write': (C, '(rst_n && hwd[`TRW_PC_IDLE_LSB]) : cfg', 'cfg[`TRW_PC_IDLE_LSB] : cfg'),
    'bit-sync mode of the next clock forgets the old mode': (C, ': bitsync_active);', ": 1'b0);"),
    'every write goes to unit 0': (C, '.we (pcfg_we[u])', '.we (pcfg_we[0])'),
    'lane 1 has the free turn': (C, '.my_slot (slot == k)', '.my_slot (slot == 2*k)'),
    'the clock counter starts at 1': (C, "tnow <= 16'd0;", "tnow <= 16'd1;"),
    'settings: word 16 goes to word 0': (G, 'wire dec = we && (waddr == w);', 'wire dec = we && (waddr[3:0] == w);'),
    'settings: data of the wrong bank': (G, 'if (waddr[0]) wdata_odd <= wdata;', 'if (!waddr[0]) wdata_odd <= wdata;'),
    'settings: latches always open': (G, '                assign gclk = clk & en_l;', '                assign gclk = clk;'),
    'settings: IDLE not stored': (G, "if (dec) q <= rst_n ? wdata[b] : 1'b0;", "if (dec) q <= 1'b0;"),
    'settings: no restart after the last word': (G, 'restart <= we && (waddr < NW);', 'restart <= we && (waddr < NW - 1);'),
    'carrier: high byte forgotten': (G, ' | (|cfg[`TRW_PC_CARRIER_MSB:`TRW_PC_CARRIER_LSB+16]))\n                                     :', ')\n                                     :'),
    'carrier: needs the address one clock longer': (HOST, 'assign pcfg_waddr   = o_pc[4:0];', "assign pcfg_waddr   = wr ? o_pc[4:0] : 5'd31;"),
    'SAMPLEOFS - PERIOD: borrow lost': (G, "((sample_mid == period_mid) && delta_q[8]);", "1'b0;"),
    'SAMPLEOFS - PERIOD: not worked out after SAMPLEOFS': (G, '(waddr <= (`TRW_PC_SAMPLEOFS_MSB / 16));', '(waddr <= (`TRW_PC_PERIOD_MSB / 16));'),
    'bit-sync mode: RXMODE ignored': (G, '\n                       && (wdata[`TRW_PC_RXMODE_MSB:`TRW_PC_RXMODE_LSB] == `TRW_PCE_RXMODE_BITSYNC);', ';'),
    'slots: K2 also changes slot 2': (S, 'wire dec = we && (waddr == w);', 'wire dec = we && (waddr == w || (waddr == 50 && w == 8));'),
    'slots: last word one bit too short': (S, '(w % 4 == 3)) ? 5 : 16;', '(w % 4 == 3)) ? 4 : 16;'),
    'slots: latches always open': (S, 'assign gclk = clk & en_l;', 'assign gclk = clk;'),
    'slots: data one clock late': (S, 'wdata_q <= wdata;', 'if (!we) wdata_q <= wdata;'),
    'channel: a taken token stays': (P, 'else if (took || filtered)', 'else if (filtered)'),
    'inputs one clock too new': ('trw_sync.v', 'q  <= s1;', 'q  <= d;'),
    'ui and uio pads swapped': (C, '{uio_s, uo_out, ui_s};', '{ui_s, uo_out, uio_s};'),
    'MISO and IRQ swapped': (C, 'irq, pad_out[5:4], miso,', 'miso, pad_out[5:4], irq,'),
    'uio enables taken from the uo pads': (C, 'assign uio_oe  = pad_oe[15:8];', 'assign uio_oe  = pad_oe[7:0];'),
    'pad owners look at pin B instead of N': (C, 'cfg[`TRW_PC_PIN_N_MSB:`TRW_PC_PIN_N_LSB];', 'cfg[`TRW_PC_PIN_B_MSB:`TRW_PC_PIN_B_LSB];'),
    'O0 and O1 of a lane swapped': (C, '+: 36]   = ot;', '+: 36]   = {ot[17:0], ot[35:18]};'),
    'unit 0 owns every pad after a reset': ('trw_pins.v', "own <= {16{3'd7}};", "own <= {16{3'd0}};"),
    'STEP reaches the other lane': (C, '.step (step[k])', '.step (step[1-k])'),
    'clearing LATE and OVERRUN swapped': (C, '.clr_late (clr_late[u]), .clr_overrun (clr_overrun[u])', '.clr_late (clr_overrun[u]), .clr_overrun (clr_late[u])'),
    'memory: the address always comes from lane 0': (C, 's_addr = l_addr[9*j +: 9];', 's_addr = l_addr[8:0];'),
    'memory: the host has the free turn too': (C, "s_en = h_en;", "s_en = h_en || slot == 2'd2;"),
    'memory: always on': ('trw_sram.v', 'wire men = en && rst_n;', 'wire men = rst_n;'),
    'memory: reads while it writes': ('trw_sram.v', '.A_REN       (!we),', ".A_REN       (1'b1),"),
    'the top module swaps uio outputs and enables': (TOP, '.uio_out (uio_out), .uio_oe (uio_oe),', '.uio_out (uio_oe), .uio_oe (uio_out),'),
    'channels are told a load too often': (C, '.p_load (p_load)', '.p_load (p_valid)'),
    'host: registers of the other lane are written': (C, '.lane_hwe (lane_hwe),', '.lane_hwe ({lane_hwe[0], lane_hwe[1]}),'),
    'host: a write to an unused word restarts the unit': (G, 'restart <= we && (waddr < NW);', 'restart <= we;'),
    'host reads the flags of the wrong lane': (C, 'rpc, pend, flags, state, regs};', 'rpc, pend, state, flags, regs};'),
    'host reads LATE and OVERRUN swapped': (C, '.overrun (overrun), .late (late),', '.overrun (late), .late (overrun),'),
    'connections: tap and enable swapped': (C, '.cfg_en (hwd[0]), .cfg_tap (hwd[1] &&', '.cfg_en (hwd[1]), .cfg_tap (hwd[0] &&'),
    'connections: BUGS #167 again: HOST_OUT as a tap': (C, '.cfg_tap (hwd[1] && !port_we[C_H])', '.cfg_tap (hwd[1])'),
    'host: pin settings can change while a lane runs': (HOST, 'wire w_pc   = wr && !(|run) &&', 'wire w_pc   = wr && !(&run) &&'),
    'channel: the host loads although the token is not taken': (H, 'assign load = load_req && free;', 'assign load = load_req;'),
    # What the blocks say, and how they are built. No proof saw these faults before December 28 (a review of the proofs).
    'host: bytes of a read word swapped': (HOST, '.rd_data (rd_data),', '.rd_data ({rd_data[7:0], rd_data[15:8]}),'),
    'host: SCK and MOSI swapped': (HOST, '.csn (csn), .sck (sck), .mosi (mosi), .miso (miso),\n        .wr', '.csn (csn), .sck (mosi), .mosi (sck), .miso (miso),\n        .wr'),
    'memory: bytes of a read word swapped': ('trw_sram.v', '.A_DOUT      (rdata)', '.A_DOUT      ({rdata[7:0], rdata[15:8]})'),
    'memory: requests of the two lanes swapped': (C, '.mem_en (l_en[k]), .mem_we (l_we[k])', '.mem_en (l_en[NL-1-k]), .mem_we (l_we[NL-1-k])'),
    'I0 and I1 taken for each other': (C, '.in_take (take[2*k +: 2])', '.in_take ({take[2*k], take[2*k+1]})'),
    'tokens taken from the wrong unit': (C, '.tx_take (take[C_U+u])', '.tx_take (take[C_U+NU-1-u])'),
    'pins A and N of a unit swapped': (C, '.a_out (a_out[u]), .a_oe (a_oe[u]), .n_out (n_out[u]), .n_oe (n_oe[u])', '.a_out (n_out[u]), .a_oe (n_oe[u]), .n_out (a_out[u]), .n_oe (a_oe[u])'),
    'enable of pin N from another unit': (C, '.n_oe (n_oe[u])', '.n_oe (n_oe[NU-1-u])'),
    'U0 built as a basic unit': (C, 'trw_pin_unit #(.FULL (FULL)', 'trw_pin_unit #(.FULL (0)'),
    'the answer fence in U2': (C, 'RX_EVENT_FENCE_UNIT = 1', 'RX_EVENT_FENCE_UNIT = 2'),
    'every unit waits for the readers of U0': (C, '.all_taken (all_taken[u])', '.all_taken (all_taken[0])'),
}
UNIT = ['trw_pin_unit.v', 'trw_pin_tx.v', 'trw_pin_rx.v', 'trw_pin_io.v', 'trw_pin_bs.v', 'trw_defs.vh', 'trw_assert.vh']
RESTARTS = {                                                # name -> (full unit, planted mistake)
    'a settings write is like a reset, basic unit': (0, None),
    'a settings write is like a reset, full unit': (1, None),
    'write is not a reset: LATE and OVERRUN stay': (0, ('trw_pin_unit.v', "if (!rst_n || restart) begin\n            late", "if (!rst_n) begin\n            late")),
    'write is not a reset: the level stays': (0, ('trw_pin_tx.v', '(!rst_n || restart) ? idle_next :', '(!rst_n) ? idle_next :')),
    'write is not a reset: the tick counter runs on': (0, ('trw_pin_rx.v', "if (!rst_n || restart) begin\n            pr", "if (!rst_n) begin\n            pr")),
    'write is not a reset: SE0 stays': (1, ('trw_pin_bs.v', "tx_se0_next = (!rst_n || restart || !active", "tx_se0_next = (!rst_n || !active")),
}
LIKE_RESET = '''read_verilog -formal -sv {verilog}
chparam -set FULL {full} -set USE_MERGED_LEVEL 1 -set USE_LEVEL_CACHE 1 -set USE_SAMPLE_DELTA 1 -set USE_BITSYNC_ACTIVE 1 trw_pin_unit
hierarchy -top trw_pin_unit
proc
flatten
chformal -remove
opt_clean
expose -evert-dff
opt_clean
rename -top unit
write_rtlil unit.il
'''


def restart(name):
    """Two copies of the unit, one in reset and one with a restart. All else equal, does every register get the same new value?
    `expose -evert-dff` makes an input NAME.q and an output NAME.d of each register, so that the new value is compared."""
    out = ROOT/'build/formal_proof_conditions'/re.sub(r'\W+', '_', name)
    out.mkdir(parents=True)
    for file in UNIT:
        shutil.copy(ROOT/'src'/file, out)
    full, mistake = RESTARTS[name]
    if mistake:
        edit(out/mistake[0], *mistake[1:])
    begin = time.monotonic()
    (out/'unit.ys').write_text(LIKE_RESET.format(full=full, verilog=' '.join(f for f in UNIT if f.endswith('.v'))))
    subprocess.run(['yosys', '-q', 'unit.ys'], cwd=out, check=True, capture_output=True)
    for copy, values in (('reset', {'rst_n': 0, 'restart': 0}), ('write', {'rst_n': 1, 'restart': 1})):
        text = re.sub(r'^module .*$', rf'module \\{copy}', (out/'unit.il').read_text(), count=1, flags=re.M)
        # not to be compared: the two inputs, as each block inside the unit sees them
        text = re.sub(r'^(  wire) output \d+ (\\\S+\.(?:rst_n|restart))$', r'\1 \2', text, flags=re.M)
        for wire, value in values.items():                  # from an input to a constant
            text, found = re.subn(rf'^(  wire) input \d+ (\\{wire})$', r'\1 \2', text, flags=re.M)
            assert found == 1, wire
            end = text.rindex('\nend')
            text = text[:end] + f"\n  connect \\{wire} 1'{value}" + text[end:]
        (out/f'{copy}.il').write_text(text)
    log = subprocess.run(['yosys', '-p', 'read_rtlil reset.il; read_rtlil write.il; miter -equiv -flatten -make_outcmp reset write both; '
                          'hierarchy -top both; opt_clean; sat -prove trigger 0 -show-outputs both'], cwd=out, capture_output=True, text=True).stdout
    (out/'log').write_text(log)
    registers = len(re.findall(r'^  wire .*output.*\.d$', (out/'unit.il').read_text(), re.M))
    if 'SAT proof finished - no model found: SUCCESS!' in log:
        different = []
    else:                                                   # an example: which registers get another value?
        different = re.findall(r'^\s+\\cmp_(\S+)\s+0\s', log, re.M)
        if 'SAT proof finished - model found: FAIL!' not in log or not different:
            raise RuntimeError(f'{name}: no answer, see {out}/log')
    right, seconds = bool(different) == bool(mistake) and registers > 40, round(time.monotonic() - begin, 1)
    print(f'{name}: {"found, " + different[0] if different else "proven"}, {registers} registers, {seconds} s'
          f'{"" if right else "  NOT EXPECTED"}', flush=True)
    return dict(status='FAIL' if different else 'PASS', seconds=seconds, right=right, registers=registers, different=different[:20])


def build(out, mistake=None, flat=False):
    """The sources with the properties inside. flat: on as many lines as before, so that a fault can be looked up by its line."""
    for file in FILES:
        shutil.copy(ROOT/'src'/file, out)
    shutil.copy(ROOT/'formal/props'/PROPS[1], out)
    if mistake:
        edit(out/mistake[0], *mistake[1:])

    def line(text):
        return ' '.join(re.sub(r' *//.*', '', text).split('\n')) if flat else text
    pieces = re.split(r'\n *// ---- for .* ----\n', (ROOT/'formal/props'/PROPS[0]).read_text())[1:]
    for (file, place), piece in zip(PLACES, pieces, strict=True):
        edit(out/file, place, line(piece) + place)
    edit(out/'trw_pins.v', '    output reg  [15:0]   pad_oe\n);', '    output reg  [15:0]   pad_oe, output wire [47:0] z_told\n); assign z_told = own;')
    edit(out/'trw_fabric.v', '    output wire [71:0] dropped\n);', '    output wire [71:0] dropped, output wire [225:0] z_told\n); assign z_told = {p_valid, p_seq, '
         'p_load, p_tok, take, cfg_we, cfg_accept, cfg_sel, cfg_tap, cfg_en, clr_dropped};')
    edit(out/HOST, '    input  wire [15:0]       mem_rdata\n);', '    input  wire [15:0]       mem_rdata, output wire [32:0] z_bus, output wire [589:0] z_reads\n); wire [19:0] z_hears; '
         'assign z_reads = {time_now, host_slot, mosi, sck, csn, late, overrun, own_q, hin_free, hout_avail, hout_head, mem_rdata, port_state, '
         'dropped, rst_n, lane_dbg};')
    edit(out/HOST, '        .rd_ack (rd_ack), .rd_done (rd_done)', '.z_bus(z_bus), .z_hears(z_hears),        .rd_ack (rd_ack), .rd_done (rd_done)')
    text = (out/HOST).read_text(); head, tail = text.rsplit('endmodule', 1)
    (out/HOST).write_text(head + 'always @(posedge clk) assert (z_hears == {csn, sck, mosi, miso, rd_data}); endmodule' + tail)
    edit(out/'trw_sram.v', '    output wire [15:0] rdata\n);', '    output wire [15:0] rdata, output wire [30:0] z_told, output wire [15:0] z_says\n);')
    edit(out/'trw_sram.v', '        .A_CLK  ', '        .z_told(z_told), .z_says(z_says), .A_CLK  ')
    pads = '{ui_in, uio_in, uo_out, uio_out, uio_oe, ena, rst_n}'     # the same at the top as inside
    edit(out/C, '    input  wire       rst_n\n);', f'    input  wire       rst_n, output wire [41:0] z_inside\n); assign z_inside = {pads};')
    edit(out/TOP, 'low to reset\n);', f'low to reset\n); wire [41:0] z_inside; always @(posedge clk) assert (z_inside == {pads});')
    edit(out/TOP, '        .ena (ena),', '        .z_inside(z_inside), .ena (ena),')
    for place, extra in TOLD:                               # what the stand-ins of the units and lanes see
        edit(out/C, place, line(extra) + place)


def one(name):
    out = ROOT/'build/formal_proof_conditions'/re.sub(r'\W+', '_', name)
    out.mkdir(parents=True)
    proof = name not in MISTAKES
    build(out, MISTAKES.get(name))
    (out/'proof.sby').write_text(SBY.format(solver=SOLVER, mode='prove' if proof else 'bmc', depth=6 if proof else 16, files='\n'.join(FILES),
                                            verilog=' '.join(f for f in FILES if f.endswith('.v'))))
    begin = time.monotonic()
    subprocess.run(['sby', '-f', '-d', 'run', 'proof.sby'], cwd=out, capture_output=True, timeout=1800)
    status = (out/'run/status').read_text().split()[0]
    right, seconds = status == ('PASS' if proof else 'FAIL'), round(time.monotonic() - begin, 1)
    print(f'{name}: {"proven" if status == "PASS" else "found" if status == "FAIL" else status}, {seconds} s'
          f'{"" if right else "  NOT EXPECTED"}', flush=True)
    return dict(status=status, seconds=seconds, right=right)


def main():
    out = ROOT/'build/formal_proof_conditions'
    shutil.rmtree(out, ignore_errors=True)
    names = [n for n in ['conditions', *RESTARTS, *MISTAKES] if not sys.argv[1:] or n in sys.argv[1:] or (sys.argv[1:] == ['proofs'] and n == 'conditions')]
    inputs = [*(ROOT/'src'/f for f in dict.fromkeys(FILES + UNIT)), *(ROOT/'formal/props'/f for f in PROPS)]
    before = {p.name: sha(p) for p in inputs}
    with ThreadPoolExecutor(min(6, os.cpu_count() or 4)) as pool:
        results = dict(zip(names, pool.map(lambda n: restart(n) if n in RESTARTS else one(n), names)))
    if before != {p.name: sha(p) for p in inputs}:
        raise RuntimeError('inputs changed during the run')
    (out/'result.json').write_text(json.dumps(dict(sha256=before, results=results), indent=2) + '\n')
    if not all(r['right'] for r in results.values()):
        sys.exit('The conditions of the proofs: NOT as expected')
    if not sys.argv[1:]:
        planted = len(MISTAKES) + sum(1 for _, mistake in RESTARTS.values() if mistake)
        print(f'The conditions of the proofs hold on the chip: proven; {planted} of {planted} planted mistakes found')


if __name__ == '__main__':
    main()
