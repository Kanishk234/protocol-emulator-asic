#!/usr/bin/env python3
"""The second half of the controls for five proofs that had only one half.

A proof needs two controls: something must really happen in it, and a planted mistake must break it. The proofs of the
memory turns, pin owners and open-drain pins had no planted mistakes. Those of host writes and timed outputs did not show
that the event they are about can happen. Each check here must end with an example found by the solver.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
import shutil
import subprocess
import time

from formal_channels import ROOT, sha

SRC, PROPS = ROOT/'src', ROOT/'formal/props'
PIN_UNIT = ['trw_pin_unit.v', 'trw_pin_tx.v', 'trw_pin_rx.v', 'trw_pin_io.v', 'trw_pin_bs.v']
CHIP = sorted(p.name for p in SRC.glob('*.v'))
MEMORY = 'delete t:RM_IHPSG13_1P_512x16_c2_bm_bist'
TX = (PROPS/'tx_pending_clock.vh').read_text() + (PROPS/'tx_carrier_effect.vh').read_text() \
    + (PROPS/'tx_level_effect.vh').read_text()

# name: (top module, files, the file with properties added, properties, planted mistake (file, old, new) or None)
WRAPPED = {'pad_ownership': ['trw_pins.v'], 'pad_open_drain': ['trw_pins.v', *PIN_UNIT]}
PLANTED = {
    'pin owner: pin N wins over pin A': ('pad_ownership', 'trw_pins.v',
        "if ({27'd0, pin_a[5*u +: 5]} == i + 8) begin",
        "if (({27'd0, pin_a[5*u +: 5]} == i + 8) && ({27'd0, pin_n[5*u +: 5]} != i + 8)) begin"),
    'pin owner: a program can take the host pins': ('pad_ownership', 'trw_pins.v', ' && !HOSTPAD[own_waddr]', ''),
    'pin owner: a wrong unit drives': ('pad_ownership', 'trw_pins.v', 'pad_out[i] = n_out[u];', 'pad_out[i] = n_out[0];'),
    'open drain: the level is driven': ('pad_open_drain', 'trw_pin_unit.v', "od ? 1'b0 : lvl;", '!lvl;'),
    'open drain: the setting is ignored': ('pad_open_drain', 'trw_pin_unit.v', 'cfg[`TRW_PC_OD_LSB];', "1'b0;"),
    'memory turn: lane 1 in the free turn': ('trw_chip', 'trw_chip.v', '.my_slot (slot == k)', '.my_slot (slot == 2*k)'),
    'memory turn: the host in every turn': ('trw_chip', 'trw_chip.v', ".host_slot (slot == 2'd3)", ".host_slot (1'b1)"),
    'memory turn: address of the wrong lane': ('trw_chip', 'trw_chip.v', 's_addr = l_addr[9*j +: 9];', 's_addr = l_addr[8:0];'),
}
HAPPENS = {
    'host write: a slot is written while the lane is halted': ('trw_host', '|slot_we'),
    'host write: a slot write for a running lane is refused': ('trw_host', 'w_sl && run[0] && o_sl[9:8] == 0'),
    'host write: a pin setting arrives while a lane runs': ('trw_host', 'wr && (|run) && o_pc < `TRW_HA_PIN_CFG_N'),
    'host write: a waiting memory write is dropped': ('trw_host', 'check_pending_write_while_running'),
    'timed output: a level is set at its time': ('trw_pin_tx', 'check_visible_lvl && check_lvl && lvl'),
    'timed output: an output is switched on at its time': ('trw_pin_tx', 'check_visible_oe && check_oe && oe'),
    'timed output: a command waits before it acts': ('trw_pin_tx', "check_pending && check_due_eq == 16'hfff8"),
    'timed output: a late command is reported': ('trw_pin_tx', 'rst_n && !restart && late_set'),
}

# A host write takes over 150 clocks of SPI, too deep for a search. Here complete writes arrive from nowhere.
ANY_HOST = '''module trw_spi(input clk, rst_n, csn, sck, mosi, output miso, output reg wr, output [15:0] wr_addr, wr_data,
    output rd_req, output [15:0] rd_addr, input [15:0] rd_data, output rd_ack, rd_done);
    (* anyseq *) reg any_wr;  (* anyseq *) reg [15:0] any_addr, any_data;
    assign miso = 0, rd_req = 0, rd_addr = 0, rd_ack = 0, rd_done = 0, wr_addr = any_addr, wr_data = any_data;
    always @* wr = rst_n && any_wr;
endmodule
'''


def add(text, properties):
    head, tail = text.rsplit('endmodule', 1)
    return head + properties + '\nendmodule' + tail


def job(name):
    folder = ROOT/'build/formal_controls'/re.sub(r'\W+', '_', name)
    folder.mkdir(parents=True)
    for path in SRC.iterdir():
        shutil.copy(path, folder)
    (folder/'trw_spi.v').write_text(ANY_HOST)
    top, extra = (PLANTED.get(name) or HAPPENS[name])[0], ''
    files = {'trw_host': ['trw_spi.v'], 'trw_pin_tx': [], 'trw_chip': [n for n in CHIP if n != 'trw_chip.v']}.get(top)
    if files is None:
        files = WRAPPED[top]
        shutil.copy(PROPS/f'{top}.sv', folder)
        formal = f'{top}.sv'
    else:
        formal = f'{top}.v'
        properties = {'trw_host': (PROPS/'host_write_guards.vh').read_text(), 'trw_pin_tx': TX,
                      'trw_chip': (PROPS/'sram_rotation.vh').read_text()}[top]
        if name in HAPPENS:
            properties = re.sub(r'\bassert\(', 'if (0) assert(', properties)
            extra = f'\nalways @(posedge clk) if (example_age >= 2) assert(!({HAPPENS[name][1]}));'
            extra = '\nreg [7:0] example_age = 0;\nalways @(posedge clk) begin example_age <= example_age + 1;' \
                    ' if (example_age == 0) assume(!rst_n); else assume(rst_n); end' + extra
        (folder/formal).write_text(add((SRC/formal).read_text(), properties + extra))
    if name in PLANTED:
        _, where, old, new = PLANTED[name]
        text = (folder/where).read_text()
        if text.count(old) != 1:
            raise RuntimeError(f'{name}: the planted mistake no longer fits')
        (folder/where).write_text(text.replace(old, new))
    (folder/'check.sby').write_text(f"""[options]
mode bmc
depth 24
aigsmt none
[engines]
abc bmc3
[script]
{'read_verilog -sv -formal -nosynthesis ' + ' '.join(files) if files else ''}
read -formal -sv {formal}
prep -top {top} -flatten
{MEMORY if top == 'trw_chip' else ''}
techmap
opt -fast
setundef -anyseq
[files]
""" + '\n'.join(p.name for p in sorted(folder.iterdir()) if p.suffix != '.sby') + '\n')
    begin = time.monotonic()
    subprocess.run(['sby', '-f', '-d', 'run', 'check.sby'], cwd=folder, capture_output=True, timeout=600)
    status = (folder/'run/status').read_text().split()[0]
    step = re.search(r'asserted in frame (\d+)', (folder/'run/logfile.txt').read_text())
    print(f'{name}: {"found in clock " + step[1] if step else status}, {time.monotonic() - begin:.0f} s', flush=True)
    return dict(status=status, clock=int(step[1]) if step else None)


def main():
    shutil.rmtree(ROOT/'build/formal_controls', ignore_errors=True)
    names = [*PLANTED, *HAPPENS]
    with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        results = dict(zip(names, pool.map(job, names)))
    sources = [SRC/n for n in CHIP] + sorted(PROPS.glob('pad_*.sv')) + [PROPS/'sram_rotation.vh', PROPS/'host_write_guards.vh']
    (ROOT/'build/formal_controls/result.json').write_text(json.dumps(
        dict(results=results, sha256={p.name: sha(p) for p in sources}), indent=2) + '\n')
    missing = [n for n in names if results[n]['status'] != 'FAIL']
    if missing:
        raise SystemExit(f'no example found: {missing}')
    print(f'{len(PLANTED)} planted mistakes found, {len(HAPPENS)} events can happen')


if __name__ == '__main__':
    main()
