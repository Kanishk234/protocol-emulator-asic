#!/usr/bin/env python3
"""The host link: SPI bits become the right words, and every address does what the specification's table says.

Three unbounded proofs (induction from a reset, all inputs free in every clock):
- own clock: trw_sync with a host whose clock is not ours. Each line changes at any moment and is seen up to one clock late,
  whatever the other lines do. With SCK <= clk/8 the chip sees each bit once, in order. MISO has changed before SCK can rise again.
- spi: trw_spi against a second description with one bit counter. For any command, address, length and any moment in
  which CS_n goes high: the same write words, read requests, MISO bits and end-of-word pulses.
- map: trw_host for each of the 65,536 addresses and any state of the chip: a read shows what the table in
  ARCHITECTURE.md section 9 names, a write reaches that one block and no other, and RUN, STEP, LIVE, IRQ follow. Memory
  words wait for the turn of the host, and a read of HOST_OUT takes a token exactly once.
Then planted mistakes, which the solver must find starting from a reset, and for the own clock what happens if a line
changes closer to SCK than allowed, or if MISO had to be ready one clock earlier.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import shutil
import subprocess
import sys
import time

from formal_channels import ROOT, sha
from reference_proof import SOLVER

SPI, HOST = ROOT/'src/trw_spi.v', ROOT/'src/trw_host.v'
JOBS = {
    'spi': (SPI, 'host_spi_reference.vh', None),
    'map': (HOST, 'host_map.vh', None),
    'spi: read and write swapped': (SPI, 'host_spi_reference.vh', ('is_wr <= nxt[7]', 'is_wr <= !nxt[7]')),
    'spi: MISO one bit late': (SPI, 'host_spi_reference.vh', ('miso <= sout[15];', 'miso <= sout[14];')),
    'spi: CS_n does not end a transfer': (SPI, 'host_spi_reference.vh', ('ph   <= P_CMD;\n                cnt  <= 4\'d0;', 'cnt  <= 4\'d0;')),
    'spi: the address does not stay after a write': (SPI, 'host_spi_reference.vh', ('ph   <= P_CMD;\n                cnt  <= 4\'d0;', 'ph   <= P_CMD;  wr_addr <= 16\'d0;\n                cnt  <= 4\'d0;')),
    'map: PEND and flags swapped': (HOST, 'host_map.vh', ('{9\'d0, ld[74:72], ld[71:68]}', '{9\'d0, ld[70:68], ld[74:71]}')),
    'map: LATE clears OVERRUN': (HOST, 'host_map.vh', ('(o_uf[2:0] == g) && wd[0]', '(o_uf[2:0] == g) && wd[1]')),
    'map: one owner address too many': (HOST, 'host_map.vh', ('(o_ow < `TRW_HA_OWNERS_N)', '(o_ow <= `TRW_HA_OWNERS_N)')),
    'map: STEP of a running lane': (HOST, 'host_map.vh', ('step <= w_step ? (wd[NL-1:0] & ~run)', 'step <= w_step ? (wd[NL-1:0])')),
    'map: a memory write is not dropped when a lane starts': (HOST, 'host_map.vh', ('hp_v && (!hp_we || !(|run))', 'hp_v')),
    'map: the word from the memory is taken too early': (HOST, 'host_map.vh', ('h_await <= mem_en && !hp_we;', 'h_await <= hp_v && !hp_we;')),
    'map: HOST_OUT takes a token that the status did not show': (HOST, 'host_map.vh', ('hout_avail_q && (!st_seen || st_av)', 'hout_avail_q')),
    'map: HOST_OUT takes a token that came too late': (HOST, 'host_map.vh', ('(ra == `TRW_HA_HOST_OUT) && hout_avail_q', '(ra == `TRW_HA_HOST_OUT) && hout_avail')),
    'map: BUGS #157 again: no way to clear a lane': (HOST, 'host_map.vh', ('(o_ln[4:0] <= `TRW_HL_FLAGS)', '(o_ln[4:0] <= `TRW_HL_STATE)')),
    'map: the pin units stay live': (HOST, 'host_map.vh', ('(live && !wd[`TRW_HA_RUN_LIVE_BIT])', 'live')),
    'map: IRQ ignores its enable': (HOST, 'host_map.vh', ('|(irq_st & irq_en)', '|(irq_st)')),
}
CLOCK = ROOT/'src/trw_sync.v'
Q = 'q  <= s1;'
OWN_CLOCK = {                                               # name -> (parameters of host_own_clock.sv, planted mistake)
    'own clock': ('HALF 4', None),
    'own clock: SCK at clk/2': ('HALF 1', None),
    'own clock: MOSI changes together with the rise of SCK': ('BEFORE 0', None),
    'own clock: MOSI changes one clock after the rise of SCK': ('AFTER 1', None),
    'own clock: MISO needed one clock earlier': ('MISO_IN 3', None),
    'own clock: MOSI not synchronized': ('HALF 4', (Q, 'q  <= {s1[2:1], d[0]};')),
    'own clock: SCK takes one clock less than MOSI': ('HALF 4', (Q, 'q  <= {s1[2], d[1], s1[0]};')),
    'own clock: SCK takes two clocks more than MOSI': ('HALF 4', (Q, 'q  <= {s1[2], late[1], s1[0]}; late <= {late[0], s1[1]};')),
}
# In the map proof a host word may arrive in any clock, so the search does not have to clock it in.
ANY_WORD = '''module trw_spi(input clk, rst_n, csn, sck, mosi, output miso, output wr, output [15:0] wr_addr, wr_data,
    output rd_req, output [15:0] rd_addr, input [15:0] rd_data, output rd_ack, rd_done);
    (* anyseq *) reg [52:0] any;
    wire load;
    assign {load, miso, wr, wr_addr, wr_data, rd_req, rd_addr, rd_done} = any;
    assign rd_ack = load || rd_done;                        // at the end of a word, the next one is loaded
endmodule
'''


def own_clock(name):
    parameter, mistake = OWN_CLOCK[name]
    folder = ROOT/'build/formal_host_link'/name.replace(': ', '-').replace(' ', '_').replace('/', '_')
    folder.mkdir(parents=True)
    text = CLOCK.read_text()
    if mistake:
        assert text.count(mistake[0]) == 1
        text = text.replace(*mistake).replace('reg [W-1:0] s1;', 'reg [W-1:0] s1; reg [1:0] late;')
    (folder/'trw_sync.v').write_text(text)
    shutil.copy(ROOT/'formal/props/host_own_clock.sv', folder)
    proof = name == 'own clock'
    (folder/'check.sby').write_text(f"""[options]
mode {'prove' if proof else 'bmc'}
depth {14 if proof else 40}
[engines]
smtbmc {SOLVER}
[script]
read_verilog -formal -sv trw_sync.v host_own_clock.sv
chparam -set {parameter} host_own_clock
prep -top host_own_clock -flatten
opt -fast
[files]
trw_sync.v
host_own_clock.sv
""")
    return ask(name, folder, not proof)


def one(name):
    path, properties, mistake = JOBS[name]
    folder = ROOT/'build/formal_host_link'/name.replace(': ', '-').replace(' ', '_')
    folder.mkdir(parents=True)
    text = path.read_text()
    if mistake:
        if text.count(mistake[0]) != 1:
            raise RuntimeError(f'{name}: the planted mistake no longer fits')
        text = text.replace(*mistake)
    head, tail = text.rsplit('endmodule', 1)
    (folder/path.name).write_text(head + (ROOT/'formal/props'/properties).read_text() + 'endmodule' + tail)
    if path == HOST:
        (folder/'trw_spi.v').write_text(ANY_WORD)
    shutil.copy(ROOT/'src/trw_defs.vh', folder)
    (folder/'check.sby').write_text(f"""[options]
mode {'bmc' if mistake else 'prove'}
depth {12 if path == HOST else 90 if mistake else 2}
{'aigsmt none' if mistake else ''}
[engines]
{'abc bmc3' if mistake else f'smtbmc {SOLVER}'}
[script]
read_verilog -formal -sv {'trw_spi.v' if path == HOST else ''} {path.name}
{'chparam -set NL 2 -set NU 4 -set NC 9 trw_host' if path == HOST else ''}
prep -top {path.stem} -flatten
{'techmap' if mistake else ''}
opt -fast
{'setundef -anyseq' if mistake else ''}
[files]
""" + '\n'.join(p.name for p in sorted(folder.iterdir()) if p.suffix != '.sby') + '\n')
    return ask(name, folder, mistake)


def ask(name, folder, mistake):
    begin = time.monotonic()
    subprocess.run(['sby', '-f', '-d', 'run', 'check.sby'], cwd=folder, capture_output=True, timeout=600)
    status = (folder/'run/status').read_text().split()[0]
    print(f'{name}: {status}, {time.monotonic() - begin:.0f} s', flush=True)
    if status != ('FAIL' if mistake else 'PASS'):
        raise RuntimeError(f'{name}: {status}, see {folder}/run/logfile.txt')
    return status


def main():
    out = ROOT/'build/formal_host_link'
    shutil.rmtree(out, ignore_errors=True)
    names = [n for n in [*OWN_CLOCK, *JOBS] if not sys.argv[1:] or n in sys.argv[1:] or (sys.argv[1:] == ['proofs'] and ':' not in n)]
    with ThreadPoolExecutor(min(6, os.cpu_count() or 4)) as pool:
        results = dict(zip(names, pool.map(lambda n: own_clock(n) if n in OWN_CLOCK else one(n), names)))
    files = SPI, HOST, CLOCK, *(ROOT/'formal/props'/f for f in ('host_spi_reference.vh', 'host_map.vh', 'host_own_clock.sv'))
    (out/'result.json').write_text(json.dumps(dict(results=results, sha256={p.name: sha(p) for p in files}), indent=2) + '\n')
    if not sys.argv[1:]:
        planted = len(names) - 3
        print(f'Host link: 3 proofs, {planted} of {planted} planted mistakes found')


if __name__ == '__main__':
    main()
