"""Try induction on native read reply service with arbitrary longer wire phases."""

import argparse
import json
from pathlib import Path

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--response-only', action='store_true')
    args = parser.parse_args()
    report = ROOT / 'docs/reports/phase4_i2c_warm_profiles.json'
    stamp = dict(json.loads(report.read_text())['source_sha256'])
    for path in (report, ROOT / 'scripts/formal_i2c_read_reply_service.py',
                 Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Read reply source inputs changed')
    base = ROOT / 'build/formal-i2c-read-reply-service-37-13'
    cfg = dump_config('proof.sby', base / 'native', 'safety')
    inputs = snapshot_manifest(cfg, base / 'native')
    if inputs != snapshot_manifest(cfg, base / 'safety/src'):
        raise ValueError('Read reply model differs from its prepared snapshot')
    suffix = '-response' if args.response_only else ''
    out = ROOT / f'build/formal-i2c-read-reply-pause{suffix}'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    for name in inputs:
        (native / name).write_bytes((base / 'safety/src' / name).read_bytes())

    service = native / 'service.sv'
    advance = ('(* anyseq *) reg resume_response;\n'
               '    wire advance=(phase!=9 && phase!=10) || resume_response;'
               if args.response_only else '(* anyseq *) reg advance;')
    # The fixed-cadence harness assumes advance under this define. Leaving
    # that assumption in place excludes the very waits this proof checks.
    text = replace_once(service.read_text(), '''wire advance=1'b1;
`ifdef TRW_FIRST_ADDRESS_WITNESS
    always @(posedge clk) assume(advance);
`endif''', advance)
    text = replace_once(text, '\nendmodule', '''
    always @(posedge clk) if(active) begin
        cover(phase==9 && age==limit && !advance);
        cover(phase==10 && age==limit && !advance);
    end
endmodule''')
    text = replace_once(text, '''if(tnow==1470) begin
            assert(phase==13 && !outstanding);''',
                        '''if(phase==13) begin
            assert(!outstanding);''')
    service.write_text(text)
    cfg = replace_once(cfg, 'mode bmc\ndepth 1486',
                       'safety: mode prove\nreachable: mode cover\nreachable: depth 1010')
    cfg = replace_once(cfg, 'btor btormc --checkall',
                       'safety: abc pdr\nreachable: btor btormc')
    cfg = replace_once(cfg, 'setundef -anyseq', 'techmap\nopt -fast\nsetundef -anyseq')
    cfg = '[tasks]\nsafety\nreachable\n' + cfg
    (native / 'proof.sby').write_text(cfg)
    witness = run_checkpoint('proof.sby', native, 'reachable', out / 'reachable',
                             'PASS', 'btor btormc', timeout_seconds=900)
    if not witness['witnesses_sha256']:
        raise ValueError('No pause witness was generated')
    proof = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                           'PASS', 'abc pdr', timeout_seconds=1800)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Read reply source inputs changed during proof')
    stalls = ('the controller response low and high phases' if args.response_only
              else 'every wire phase')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proof=proof, reachable=witness, phase4_gate_complete=False,
        scope='Unbounded safety for a native read from the initialized image, '
              'arbitrary second byte and controller ACK or NACK. Independent '
              f'extra waits are permitted after the minimum of {stalls}. '
              'Does not assert progress when the controller stops advancing.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
