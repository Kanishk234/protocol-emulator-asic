#!/usr/bin/env python3
"""Write the gates of the routed netlist as equations, so that Verilator can run whole programs on them.

  python scripts/netlist_functions.py NETLIST LIBERTY OUTPUT.v

Yosys replaces each standard cell by its function in the Liberty file. Every flip-flop, latch, clock gate and wire of
the netlist stays, and the SRAM macro keeps its own model. There are no delays, and Verilator has no unknown values.
"""
from pathlib import Path
import sys

from formal_netlist_equivalence import FILL, ICG, ROOT, SRAM, STUB, TOP, yosys

GATE = f'''
module {ICG}(output GCLK, input CLK, input GATE);       // the library's clock gate: a latch, open while CLK is low
    reg open;
    always @* if (!CLK) open = GATE;
    assign GCLK = CLK && open;
endmodule
'''


def main(netlist, liberty, output):
    output = Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    stub = output.with_suffix('.stub.v')
    stub.write_text(STUB)
    yosys(f'read_liberty -ignore_miss_func {liberty}; read_verilog -lib {stub} {ROOT}/src/{SRAM}.v; '
          f'read_verilog {netlist}; delete {TOP}/{FILL.replace(" ", f" {TOP}/")}; hierarchy -check -top {TOP}; proc; '
          f'flatten -noscopeinfo; opt_clean; check -assert; write_verilog -noattr {output}', output.with_suffix('.log'))
    stub.unlink()
    with output.open('a') as file:
        file.write(GATE)


if __name__ == '__main__':
    main(*sys.argv[1:])
