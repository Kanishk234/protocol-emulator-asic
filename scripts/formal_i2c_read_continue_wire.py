"""Extend the full-profile write/readback model through an ACK and second byte."""

import argparse
import json
from pathlib import Path

from check_i2c_warm_profiles import PROFILES
from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('low_clocks', type=int, choices=[row[1] for row in PROFILES])
    args = parser.parse_args()
    profile, low, high, setup = next(row for row in PROFILES if row[1] == args.low_clocks)
    report = ROOT / 'docs/reports/phase4_i2c_readback_profiles.json'
    stamp = dict(json.loads(report.read_text())['source_sha256'])
    for path in (report, ROOT / 'scripts/formal_i2c_readback_wire_profile.py',
                 Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native readback sources changed')
    base = ROOT / f'build/formal-i2c-readback-wire-{low}-{high}'
    snapshot = base / 'safety' / 'src'
    config = dump_config('proof.sby', base / 'native', 'safety')
    inputs = snapshot_manifest(config, base / 'native')
    if any(sha(snapshot / name) != digest for name, digest in inputs.items()):
        raise ValueError('Readback model differs from the prepared proof snapshot')

    out = ROOT / f'build/formal-i2c-read-continue-wire-{low}-{high}'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    for name in inputs:
        (native / name).write_bytes((snapshot / name).read_bytes())
    service = native / 'service.sv'
    text = service.read_text()
    text = replace_once(text, 'phase!=33 && phase!=35 && phase!=37;',
                        'phase!=33 && phase!=35 && phase!=37 && phase!=39 && phase!=41;')
    text = replace_once(text, 'phase==37 || phase==38 ?',
                        'phase==35 || phase==36 || phase==41 || phase==42 ?')
    text = replace_once(text, 'phase<39', 'phase<43')
    text = replace_once(text, '''                    36: phase<=37;
                    37: phase<=38;
                    38: phase<=39;''', '''                    36: begin read_index<=0;phase<=37;end
                    37: phase<=38;
                    38: if(read_index==7) phase<=39;
                        else begin read_index<=read_index+1'b1;phase<=37;end
                    39: phase<=40;
                    40: phase<=41;
                    41: phase<=42;
                    42: phase<=43;''')
    text = replace_once(text, 'phase==28 || phase==39', 'phase==28 || phase==43')
    text = replace_once(text, 'phase==16 || phase==39', 'phase==16 || phase==43')
    text = replace_once(text, '            if(phase==36) assert(!target_oe && raw_sda);',
                        '''            if(phase==36) assert(!target_oe && !raw_sda);
            if(phase==38) assert(raw_sda);
            if(phase==40) assert(!target_oe && raw_sda);''')
    text = replace_once(text, '    reg wrote=0;', '''    reg prefetched_next=0;
    reg [3:0] second_samples=0;
    always @(posedge clk) if(active) begin
        if(phase>=29 && phase<=36 && memory_en && !memory_we && memory_addr==9'd72)
            prefetched_next<=1;
        if(phase==38 && age==0) begin
            assert(prefetched_next);
            second_samples<=second_samples+1'b1;
        end
    end
    reg wrote=0;''')
    old_deadline = 69 * (low + high) + 160
    deadline = old_deadline + 9 * (low + high)
    text = replace_once(text, f'if(tnow=={old_deadline})', f'if(tnow=={deadline})')
    text = replace_once(text, 'phase==39 && delimiters==4 && samples==8',
                        'phase==43 && delimiters==4 && samples==8 && second_samples==8')
    service.write_text(text)
    text = replace_once((base / 'native' / 'proof.sby').read_text(),
                        f'proof: depth {old_deadline+12}', f'proof: depth {deadline+12}')
    (native / 'proof.sby').write_text(text)
    proof = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                           'PASS', 'btor btormc', timeout_seconds=2400)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native readback sources changed during proof')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proof=proof, profile=profile, low_clocks=low,
        high_clocks=high, setup_clocks=setup, phase4_gate_complete=False,
        scope='Full fixed-profile native EEPROM write of one symbolic byte, STOP, '
              'warm random read, controller ACK, read of the next prefetched byte '
              'from the initialized address 72, controller NACK and final STOP.',
    ), indent=2) + '\n')


if __name__ == '__main__':
    main()
