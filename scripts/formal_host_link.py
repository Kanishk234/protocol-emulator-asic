#!/usr/bin/env python3
"""The host link: SPI bits become the right words, and every address does what the specification's table says.

Two unbounded proofs (induction from a reset, all inputs free in every clock):
- spi: trw_spi against a second description with one bit counter. For any command, address, length and any moment in
  which CS_n goes high: the same write words, read requests, MISO bits and end-of-word pulses.
- map: trw_host for each of the 65,536 addresses and any state of the chip: a read shows what the table in
  ARCHITECTURE.md section 9 names, a write reaches that one block and no other, and RUN, STEP, LIVE, IRQ follow.
Then planted mistakes, which the solver must find starting from a reset. Not covered: the synchronisers in front, and
the clocks that a read of the SRAM needs (tested in test_internal/host and test_internal/l2).
"""
from concurrent.futures import ThreadPoolExecutor
import json
import shutil
import subprocess
import time

from formal_channels import ROOT, sha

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
    'map: IRQ ignores its enable': (HOST, 'host_map.vh', ('|(irq_st & irq_en)', '|(irq_st)')),
}
# In the map proof a host word may arrive in any clock, so the search does not have to clock it in.
ANY_WORD = '''module trw_spi(input clk, rst_n, csn, sck, mosi, output miso, output wr, output [15:0] wr_addr, wr_data,
    output rd_req, output [15:0] rd_addr, input [15:0] rd_data, output rd_ack, rd_done);
    (* anyseq *) reg [51:0] any;
    assign {miso, wr, wr_addr, wr_data, rd_req, rd_addr, rd_done} = any;
    assign rd_ack = rd_done;
endmodule
'''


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
{'abc bmc3' if mistake else 'smtbmc bitwuzla'}
[script]
read_verilog -formal -sv {'trw_spi.v' if path == HOST else ''} {path.name}
{'chparam -set NL 2 -set NU 4 -set NC 9 trw_host' if path == HOST else ''}
prep -top {path.stem} -flatten
{'techmap' if mistake else ''}
opt -fast
{'setundef -anyseq' if mistake else ''}
[files]
""" + '\n'.join(p.name for p in sorted(folder.iterdir()) if p.suffix != '.sby') + '\n')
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
    with ThreadPoolExecutor(4) as pool:
        results = dict(zip(JOBS, pool.map(one, JOBS)))
    files = SPI, HOST, ROOT/'formal/props/host_spi_reference.vh', ROOT/'formal/props/host_map.vh'
    (out/'result.json').write_text(json.dumps(dict(results=results, sha256={p.name: sha(p) for p in files}), indent=2) + '\n')
    print(f'Host link: 2 proofs, {len(JOBS) - 2} of {len(JOBS) - 2} planted mistakes found')


if __name__ == '__main__':
    main()
