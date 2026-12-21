"""Prove a full-profile compiled write, STOP, random readback and NACK."""

import argparse
import json
from pathlib import Path
import re

from check_i2c_warm_profiles import PROFILES
from check_i2c_write_profiles import extend_readback, prepare, write_sequence
from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('low_clocks', type=int, choices=[row[1] for row in PROFILES])
    args = parser.parse_args()
    profile, low, high, setup = next(row for row in PROFILES if row[1] == args.low_clocks)
    parent = ROOT / 'docs/reports/phase4_i2c_readback_profiles.json'
    stamp = dict(json.loads(parent.read_text())['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native readback sources changed')

    out = ROOT / f'build/formal-i2c-readback-wire-{low}-{high}'
    native = out / 'native'
    prepare(native)
    service = native / 'service.sv'
    text = extend_readback(write_sequence(service.read_text()))
    text = replace_once(text, 'reg [5:0] age=0;', 'reg [6:0] age=0;')
    start = text.index('    wire [5:0] limit=')
    stop = text.index(';', start)
    text = (text[:start] + f'    wire [6:0] limit=phase==1 ? 39 : '
            f'phase==16 ? {low-1} : raw_scl ? {high-1} : {low-1}' + text[stop:])
    text = replace_once(text, '    reg prior_sda, prior_scl;', f'''
    localparam ACK_SETUP_START={low-setup};
    reg prior_sda, prior_scl;''')
    text = replace_once(text, ' && age>=3) assert(target_low);',
                        ' && age>=ACK_SETUP_START) assert(target_low);')
    text = replace_once(text, 'if(tnow==390) assert(phase==14',
                        'if(phase==14 && age==10) assert(phase==14')
    text = re.sub(r'(?m)^\s*cover\([^\n]*\);\n', '\n', text)
    # The complete frame has seven nine-clock groups and a few delimiter
    # phases. Check the terminal condition after all of them have elapsed.
    deadline = 69 * (low + high) + 160
    text = replace_once(text, '\nendmodule', f'''
    always @(posedge clk) if(active) begin
        if(phase<14 && prior_scl && raw_scl && prior_sda!=raw_sda)
            assert(phase==1 && age==0 && !raw_sda);
        if(tnow=={deadline}) begin
            assert(phase==39 && delimiters==4 && samples==8);
            assert(observed_byte==written_byte && wrote && stored=={{8'd0,written_byte}});
            assert(raw_scl && raw_sda && !target_oe);
        end
    end
endmodule''')
    service.write_text(text)
    config = native / 'proof.sby'
    text = replace_once(config.read_text(), 'proof: depth 420', f'proof: depth {deadline+12}')
    text = replace_once(text, 'proof: abc bmc3', 'proof: btor btormc')
    config.write_text(text.replace('\ntechmap\n', '\n').replace('\nopt -fast\n', '\n'))
    proof = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                           'PASS', 'btor btormc', timeout_seconds=2400)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native readback sources changed during proof')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proof=proof, profile=profile,
        low_clocks=low, high_clocks=high, setup_clocks=setup,
        phase4_gate_complete=False,
        scope='Bounded compiled native write of a symbolic byte at the end '
              'of a page, STOP, fresh START, pointer write, repeated START, '
              'random readback, controller NACK and final STOP. Fixed address '
              'and cadence. Checks six ACK windows, every read data bit and '
              'intentional high-phase SDA transitions.',
    ), indent=2) + '\n')


if __name__ == '__main__':
    main()
