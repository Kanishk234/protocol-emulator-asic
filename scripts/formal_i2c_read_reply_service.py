"""Prove L1 reply delivery and the next read byte on the native wire model."""

import argparse
import json
from pathlib import Path

from check_i2c_warm_profiles import PROFILES, extend_cold, prepare_cold, profile_testbench
from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('low_clocks', type=int, choices=[row[1] for row in PROFILES])
    args = parser.parse_args()
    profile, low, high, setup = next(row for row in PROFILES if row[1] == args.low_clocks)
    parent = ROOT / 'docs/reports/phase4_i2c_warm_profiles.json'
    prior = json.loads(parent.read_text())
    stamp = dict(prior['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Warm profile sources changed')

    out = ROOT / f'build/formal-i2c-read-reply-service-{low}-{high}'
    native = out / 'native'
    prepare_cold(native)
    service = native / 'service.sv'
    base = profile_testbench(extend_cold(service.read_text()))
    if sha_text(base) != prior['testbench_sha256']:
        raise ValueError('Unexpected warm profile model')
    text, _ = base.split('\nmodule profile_runner;', 1)
    text = replace_once(text, 'wire controller_nack=`NACK;',
                        '(* anyconst *) reg controller_nack;\n'
                        '    (* anyconst *) reg [7:0] warm_value;')
    text = replace_once(text, 'LOW=`LOW, HIGH=`HIGH, SETUP=`SETUP;',
                        f'LOW={low}, HIGH={high}, SETUP={setup};')
    text = replace_once(text, "16'h00a5", "{8'h00,warm_value}")
    text = replace_once(text, "16'h70a5", "8'h70,warm_value")
    text = text.replace("8'ha5", 'warm_value')
    deadline = 27*(low+high)+120
    text = replace_once(text, '\nendmodule', f'''
    reg [3:0] reply_age=0;
    reg outstanding=0;
    reg [1:0] reply_count=0;
    reg [4:0] reply_sda_history=0;
    always @(posedge clk) if(active) begin
        reply_sda_history<={{reply_sda_history[3:0],raw_sda}};
        if(outstanding) begin
            assert(memory_valid[0] && reply_age<=7);
            if(released[6]) begin
                assert(reply_count<(controller_nack ? 1 : 2));
                outstanding<=0;
                reply_count<=reply_count+1'b1;
            end else reply_age<=reply_age+1'b1;
        end
        if(memory_load[0]) begin
            assert(!outstanding || released[6]);
            outstanding<=1;
            reply_age<=0;
        end
        if(phase==12 && age==0)
            assert(reply_sda_history=={{5{{warm_value[7-read_index]}}}});
        if(tnow=={deadline}) begin
            assert(phase==13 && !outstanding);
            assert(reply_count==(controller_nack ? 1 : 2));
        end
    end
endmodule''')
    service.write_text(text)
    config = native / 'proof.sby'
    cfg = config.read_text()
    for a, b in (
        ('proof: mode prove', 'proof: mode bmc'),
        ('proof: depth 32', f'proof: depth {deadline+16}'),
        ('proof: smtbmc z3', 'proof: btor btormc --checkall'),
        ('proof: read -formal -sv -I.', 'proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.'),
    ):
        cfg = replace_once(cfg, a, b)
    config.write_text(cfg)
    proof = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                           'PASS', 'btor btormc --checkall', timeout_seconds=1500)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Warm profile sources changed during proof')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proof=proof, profile=profile,
        low_clocks=low, high_clocks=high, setup_clocks=setup, phase4_gate_complete=False,
        scope='Fixed address and wire cadence. Arbitrary second byte and either '
              'controller response. Checks native reply delivery within seven '
              'clocks, second-byte data setup and NACK release.',
    ), indent=2)+'\n')


def sha_text(text):
    from hashlib import sha256
    return sha256(text.encode()).hexdigest()


if __name__ == '__main__':
    main()
