"""Prove full-profile I2C address, pointer and data ACKs for one native write."""

import argparse
import json
from pathlib import Path
import re

from check_i2c_warm_profiles import PROFILES
from check_i2c_write_profiles import prepare, write_sequence
from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('low_clocks', type=int, choices=[row[1] for row in PROFILES])
    args = parser.parse_args()
    profile, low, high, setup = next(row for row in PROFILES if row[1] == args.low_clocks)
    parent = ROOT / 'docs/reports/phase4_i2c_write_profiles.json'
    stamp = dict(json.loads(parent.read_text())['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native write sources changed')

    out = ROOT / f'build/formal-i2c-write-wire-{low}-{high}'
    native = out / 'native'
    prepare(native)
    service = native / 'service.sv'
    text = write_sequence(service.read_text())
    text = replace_once(text, 'reg [5:0] age=0;', 'reg [6:0] age=0;')
    start = text.index('    wire [5:0] limit=')
    end = text.index(';', start)
    text = text[:start]+f"    wire [6:0] limit=phase==1 ? 39 : raw_scl ? {high-1} : {low-1}"+text[end:]
    text = replace_once(text, ' && age>=3) assert(target_low);',
                        f' && age>={low-setup}) assert(target_low);')
    deadline = 29*(low+high)+100
    text = replace_once(text, 'if(tnow==390)', f'if(tnow=={deadline})')
    text = re.sub(r'(?m)^\s*cover\([^\n]*\);\n', '\n', text)
    monitor = """
    reg observed=0;
    reg old_scl=1, old_sda=1;
    always @(posedge clk) begin
        observed<=active;
        old_scl<=raw_scl;
        old_sda<=raw_sda;
        if(active && observed && old_scl && raw_scl && old_sda!=raw_sda)
            assert(phase==1 && age==0 && !raw_sda);
    end
"""
    service.write_text(replace_once(text, '\nendmodule', monitor + '\nendmodule'))
    config = native / 'proof.sby'
    config.write_text(replace_once(config.read_text(), 'proof: depth 420',
                                   f'proof: depth {deadline+20}'))
    proof = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                           'PASS', 'abc bmc3', timeout_seconds=900)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native write sources changed during proof')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proof=proof, profile=profile,
        low_clocks=low, high_clocks=high, setup_clocks=setup,
        phase4_gate_complete=False,
        scope='Bounded native compiled write at a fixed full wire profile, one matched '
              'address and symbolic byte at the end of a write page. Checks three wire ACKs, '
              'SDA stability and SRAM update. Later readback and recovery remain separate.',
    ), indent=2) + '\n')


if __name__ == '__main__':
    main()
