#!/usr/bin/env python3
"""Do the proofs catch six faults that each got past the one test they were planted against?

  python scripts/six_faults.py          from the project venv, with the OSS CAD suite on PATH

docs/reports/SIX_FAULTS.md has the story. Each fault is planted, with the same edit, in a copy of the block
that scripts/formal_proof_conditions.py and scripts/formal_lane_reference.py already prove. src/ is never changed. The proofs
must go through on the chip as it is, and the solver must find a counterexample for every fault. A run that stops for any other
reason counts as a failure of this script.
Then it asks what M07 can do: formal/props/memory_data_use.sv proves that nobody looks at the memory's data after a write.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import re
import shutil
import subprocess
import sys
import time

import formal_lane_reference as lane
import formal_proof_conditions as chip
from formal_channels import ROOT
from reference_proof import SOLVER, edit

OUT = ROOT/'build/six_faults'
FAULTS = {                                                  # the numbers are from the first campaign
    'M03': ('trw_chip.v', "if (!rst_n) tnow <= 16'd0;", "if (!rst_n) tnow <= 16'd1;"),
    'M06': ('trw_sram.v', 'wire men = en && rst_n;', 'wire men = en;'),
    'M07': ('trw_sram.v', '.A_REN       (!we),', ".A_REN       (1'b1),"),
    'M10': ('trw_sram.v', '.A_ADDR      (addr),', ".A_ADDR      ({1'b0, addr[7:0]}),"),
    'M16': ('lane', 'wire [11:0] onehot = rt_ok ? first_urgent : first_ready;', 'wire [11:0] onehot = first_ready;'),
    'M21': ('trw_sync.v', 'q  <= s1;', 'q  <= d;'),
}
GOOD = {'whole chip, no fault': chip, 'lane, no fault': lane, 'lane, no fault, in the form for the search': lane}
DATA = {f'{who}: memory data {what}': (top, control) for who, top in (('lane', 'two_lanes'), ('host', 'two_hosts'))
        for what, control in (('used only after its own read', False), ('different after a read (control)', True))}
SBY = '''[options]
mode {mode}
depth {depth}
[engines]
smtbmc {solver}
[script]
read_verilog -formal -sv {define} {files} memory_data_use.sv
prep -top {top} -flatten
opt -fast
[files]
{files_too}
trw_defs.vh
trw_assert.vh
memory_data_use.sv
'''


def registers(text):
    """The names of all registers with a clock."""
    names = [n.strip() for line in re.findall(r'^    reg\s+(?:\[[^\]]*\]\s*)?([\w, ]+);', text, re.M) for n in line.split(',')]
    names += re.findall(r'output reg\s+(?:\[[^\]]*\]\s*)?(\w+)', text)
    clocked = text[text.index('always @(posedge clk) begin'):]
    return [n for n in names if re.search(rf'\b{n}(\[[^=<]*\])?\s*<=', clocked)]


def data_use(folder, top, control):
    folder.mkdir(parents=True)
    files = ['trw_lane.v', 'trw_alu.v'] if top == 'two_lanes' else ['trw_host.v', 'trw_spi.v']
    for file in [*files, 'trw_defs.vh', 'trw_assert.vh']:
        shutil.copy(ROOT/'src'/file, folder)
    shutil.copy(ROOT/'formal/props/memory_data_use.sv', folder)
    if top == 'two_lanes':
        every = ', '.join(registers((folder/files[0]).read_text()))
        edit(folder/files[0], lane.OTHER_PROOF, '')         # proven elsewhere, with the channels
        edit(folder/files[0], '`TRW_ASSERT(!take_unavail, "a lane takes an input that is not available")', '')
        edit(folder/files[0], 'dbg_rz\n);', 'dbg_rz, output wire [1:0] z_ret, output wire [599:0] z_state\n);\n'
             f'    assign z_ret = ret; assign z_state = {{{every}}};')
    else:
        own, spi = (', '.join(registers((folder/file).read_text())) for file in files)
        edit(folder/files[1], 'rd_done\n);', f'rd_done, output wire [299:0] z_state\n);\n    assign z_state = {{{spi}}};')
        edit(folder/files[0], 'mem_rdata\n);', 'mem_rdata, output wire z_ret, output wire [599:0] z_state\n);\n    wire [299:0] z_spi;\n'
             f'    assign z_ret = h_await; assign z_state = {{z_spi, {own}}};')
        edit(folder/files[0], '.rd_done (rd_done)', '.rd_done (rd_done), .z_state(z_spi)')
    (folder/'proof.sby').write_text(SBY.format(mode='bmc' if control else 'prove', depth=DEPTH[top, control], solver=SOLVER, top=top,
                                               define='-DCONTROL' if control else '', files=' '.join(files), files_too='\n'.join(files)))


DEPTH = {('two_lanes', False): 2, ('two_lanes', True): 14, ('two_hosts', False): 2, ('two_hosts', True): 80}


def run(name):
    folder = OUT/re.sub(r'\W+', '_', name)
    begin = time.monotonic()
    if name in DATA:
        data_use(folder, *DATA[name])
        want = 'FAIL' if DATA[name][1] else 'PASS'
    elif name == 'M16' or GOOD.get(name) is lane:
        lane.build(folder, FAULTS.get(name), lane.PROOF if name == 'lane, no fault' else lane.SEARCH)
        want = 'FAIL' if name in FAULTS else 'PASS'
    else:
        folder.mkdir(parents=True)
        chip.build(folder, FAULTS.get(name))
        want = 'FAIL' if name in FAULTS else 'PASS'
        (folder/'proof.sby').write_text(chip.SBY.format(
            solver=SOLVER, mode='bmc' if name in FAULTS else 'prove', depth=16 if name in FAULTS else 6, files='\n'.join(chip.FILES),
            verilog=' '.join(f for f in chip.FILES if f.endswith('.v'))))
    subprocess.run(['sby', '-f', '-d', 'run', 'proof.sby'], cwd=folder, capture_output=True, timeout=1800)
    status = (folder/'run/status').read_text().split()[0]
    log = (folder/'run/logfile.txt').read_text()
    seen = [f'{file} line {line}, clock {step}' for file, line, step in re.findall(r'failed assertion .* at (\S+?):(\d+)\S* step (\d+)', log)]
    engine = folder/'run/engine_0/logfile.txt'
    if not seen and engine.exists():                        # abc numbers its outputs and names no line
        seen = [f'output {n}, clock {step}' for n, step in re.findall(r'Output (\d+) of miter .* was asserted in frame (\d+)', engine.read_text())]
    right = status == want and bool(seen) == (want == 'FAIL')
    print(f'{name}: {"caught" if name in FAULTS and right else status}, {time.monotonic() - begin:.0f} s'
          f'{", " + seen[0] if seen else ""}{"" if right else "  NOT EXPECTED"}', flush=True)
    return dict(status=status, right=right, counterexample=seen)


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    names = [*GOOD, *FAULTS, *DATA]
    with ThreadPoolExecutor(4) as pool:
        results = dict(zip(names, pool.map(run, names)))
    (OUT/'result.json').write_text(json.dumps(results, indent=1) + '\n')
    if not all(r['right'] for r in results.values()):
        sys.exit('six faults: NOT as expected')
    print(f'{len(FAULTS)} of {len(FAULTS)} faults caught by the proofs, and M07 changes nothing that a lane or the host uses')


if __name__ == '__main__':
    main()
