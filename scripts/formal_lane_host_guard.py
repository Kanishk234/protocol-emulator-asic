#!/usr/bin/env python3
"""Prove the source-extracted final lane-register host-write effect."""
import json
import re
import subprocess

from formal_channels import ROOT, sha


def main():
    lane = ROOT / 'src/trw_lane.v'
    text = lane.read_text()
    # This is the final host-update block, after normal lane execution. No
    # other executable reference to host_we may be left outside this slice.
    pattern = r'(?m)^            if \(host_we && !run\) begin\n.*?^            end$'
    blocks = list(re.finditer(pattern, text, re.S | re.M))
    if len(blocks) != 1:
        raise ValueError('Expected exactly one final lane host-write block')
    block = blocks[0]
    rest = text[:block.start()] + text[block.end():]
    rest = re.sub(r'//[^\n]*', '', rest)
    # The clear (H2a) is the one other use: only on a halted lane, and only for word 5.
    clear = 'wire clear = host_we && !run && (host_sel == 3\'d5);'
    if rest.count(clear) != 1:
        raise ValueError('Unexpected guard on the clear of a lane')
    rest = rest.replace(clear, '')
    if len(re.findall(r'\bhost_we\b', rest)) != 1:
        raise ValueError('Host write enable is used outside the reviewed slice')
    if not text[block.end():].lstrip().startswith('end\n    end'):
        raise ValueError('Host write is no longer the final lane update')
    effect = block.group().replace('<=', '=').replace('state =', 'next_state =')
    effect = effect.replace('regs[', 'next_regs[')
    header = '''module lane_host_guard(
    input run, host_we, input [2:0] host_sel,
    input [15:0] host_wdata, input [3:0] state, input [63:0] regs);
    reg [3:0] next_state;
    reg [63:0] next_regs;
    integer index;
    always @* begin
        next_state = state;
        next_regs = regs;
'''
    properties = '''
        if (run || !host_we) begin
            assert(next_state == state);
            assert(next_regs == regs);
        end else if (host_sel[2]) begin
            assert(next_state == host_wdata[3:0]);
            assert(next_regs == regs);
        end else begin
            assert(next_state == state);
            for (index = 0; index < 4; index = index + 1)
                if (host_sel[1:0] == index)
                    assert(next_regs[16*index +: 16] == host_wdata);
                else
                    assert(next_regs[16*index +: 16] == regs[16*index +: 16]);
        end
    end
endmodule
'''
    output = ROOT / 'build/formal_lane_host_guard'
    output.mkdir(parents=True, exist_ok=True)
    results = {}
    for name, body, expected in [
        ('native', effect, 'no model found: SUCCESS!'),
        ('unguarded', effect.replace('host_we && !run', 'host_we'), 'model found: FAIL!'),
    ]:
        source = output / (name + '.v')
        source.write_text(header + body + properties)
        command = f'read_verilog -formal -sv {source}; prep -top lane_host_guard; chformal -lower; sat -prove-asserts'
        result = subprocess.run(['yosys', '-QT', '-p', command], capture_output=True, text=True)
        log = output / (name + '.log')
        log.write_text(result.stdout + result.stderr)
        if result.returncode or expected not in result.stdout:
            raise RuntimeError('Unexpected lane host guard result: ' + name)
        results[name] = dict(outcome=expected, log_sha256=sha(log))
        print(name + ': ' + expected)
    receipt = dict(scope='Combinational proof of the source-extracted final host-write block with arbitrary incoming register/state values. Running lanes ignore the host effect; halted writes update the selected target. Normal execution, transport and lane-register readback are outside this slice.',
                   source_sha256=sha(lane), runner_sha256=sha(__file__),
                   source_slice=block.group(), results=results)
    (output / 'result.json').write_text(json.dumps(receipt, indent=2) + '\n')


if __name__ == '__main__':
    main()
