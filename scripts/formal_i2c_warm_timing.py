"""Prove the native warm response window on the bounded two-byte schedule."""
import json
import re
from pathlib import Path

from check_i2c_warm_profiles import extend_cold
from formal_channels import ROOT, sha
from formal_i2c_native_read_logic import prepare as prepare_cold
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint


def prepare(folder):
    prepare_cold(folder)
    path = folder / 'service.sv'
    text = extend_cold(path.read_text())
    cold, warm = text.split('    reg warm_command_seen=0;', 1)
    cold, count = re.subn(r'\bassert\s*\(.*?\);', 'begin end', cold, flags=re.S)
    if count < 100:
        raise ValueError('Unexpected cold assertion inventory')
    cold = re.sub(r'\bbegin end([a-zA-Z_])', r'begin end \1', cold)
    text = cold + '    reg warm_command_seen=0;' + warm
    text = replace_once(text, '    (* anyconst *) reg controller_nack;', '''    (* anyconst *) reg controller_nack;
    (* anyconst *) reg [1:0] timing_profile;
    always @(posedge clk) assume(timing_profile != 3);
    wire [5:0] response_low_limit=timing_profile==0 ? 60 : timing_profile==1 ? 32 : 20;
    wire [5:0] response_high_limit=timing_profile==0 ? 59 : timing_profile==1 ? 12 : 24;''')
    old_limit = next(line for line in text.splitlines() if 'wire [5:0] limit=' in line)
    text = replace_once(text, old_limit, '''    wire [5:0] limit=phase==1 ? 6'd39 : phase==3 && bit_index==7 ? 6'd12 :
        phase==9 ? response_low_limit : phase==10 ? response_high_limit : 6'd3;''')
    text = replace_once(text, '        if(phase==10) assert(!target_oe && raw_sda==controller_nack);',
        '''        if(phase==9 && age>=response_low_limit-5) assert(!target_oe);
        if(phase==10) assert(!target_oe && raw_sda==controller_nack);
        if(tnow==410) assert(phase==13);''')
    path.write_text(text)
    config = folder / 'proof.sby'
    text = config.read_text()
    for old, new in (
        ('proof: mode prove', 'proof: mode bmc'),
        ('proof: depth 32', 'proof: depth 420'),
        ('cover: depth 230', 'cover: depth 330'),
        ('proof: smtbmc z3', 'proof: abc bmc3'),
        ('proof: read -formal -sv -I.', 'proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.'),
    ):
        text = replace_once(text, old, new)
    config.write_text(text)


def main():
    out = ROOT / 'build/formal-i2c-two-byte'
    out.mkdir(parents=True, exist_ok=True)
    result = out / 'warm-timing-result.json'
    result.unlink(missing_ok=True)
    parent = ROOT / 'docs/reports/phase4_i2c_native_read_induction.json'
    required = json.loads(parent.read_text())['source_sha256']
    names = set(required) | {
        str(parent.relative_to(ROOT)), str(Path(__file__).resolve().relative_to(ROOT)),
        'scripts/check_i2c_warm_profiles.py',
    }
    stamp = {name: sha(ROOT / name) for name in sorted(names)}
    if any(stamp[name] != digest for name, digest in required.items()):
        raise ValueError('Warm timing inputs differ from cold proof')
    folder = out / 'warm-profile-abc-source'
    prepare(folder)
    safety = run_checkpoint('proof.sby', folder, 'safety', out / 'warm-profile-abc',
                            'PASS', 'abc bmc3', timeout_seconds=900)
    if stamp != {name: sha(ROOT / name) for name in stamp}:
        raise ValueError('Warm timing proof inputs changed')
    result.write_text(json.dumps(dict(source_sha256=stamp, safety=safety, depth=420,
        response_profiles=[[65, 60], [37, 13], [25, 25]], phase4_gate_complete=False,
        scope='Native L0/L1, fabric, pads and one-clock SRAM model for one fixed read address. '
              'Profile lengths apply to the controller response clock only. Synthetic data-bit '
              'cadence, SDA release at the ninth clock, one verified next-byte or NACK endpoint.'), indent=2)+'\n')


if __name__ == '__main__':
    main()
