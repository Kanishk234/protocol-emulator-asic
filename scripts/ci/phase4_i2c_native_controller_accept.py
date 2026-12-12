"""Accept matched native-controller induction, covers, diagnostic and controls."""
import argparse
import json
from pathlib import Path
import sys
from phase4_coverage import ROOT, sha
from phase4_i2c_read_byte_witness import verify_record
from phase4_i2c_native_controller import main as review_finite


def main(run, artifact_root, output):
    if not run.isdecimal():
        raise ValueError('Missing numeric cloud run identity')
    artifact_root, output = Path(artifact_root), Path(output)
    output.unlink(missing_ok=True)
    folders, stages = {}, {}
    for stage in ['induction', 'witness', 'diagnostic', 'controls']:
        folder = artifact_root/f'cloud-i2c-native-controller-{stage}-{run}'
        data = json.loads((folder/('stage-'+stage+'.json')).read_text())
        if str(data['ci_run']) != run or data['stage'] != stage:
            raise ValueError('Mixed native-controller cloud stages')
        folders[stage], stages[stage] = folder, data
    base = stages['induction']
    for data in stages.values():
        if data['source_sha256'] != base['source_sha256'] or data['source_revision'] != base['source_revision']:
            raise ValueError('Native stage sources differ')
    for name, digest in base['source_sha256'].items():
        if sha(ROOT/name) != digest:
            raise ValueError('Changed native-controller source: '+name)
    safety = base['proofs']['safety']
    if safety['status'] != 'PASS' or safety['engine'] != 'smtbmc z3':
        raise ValueError('Missing unbounded native induction')
    verify_record(folders['induction']/'safety', safety)
    if 'successful proof by k-induction.' not in (folders['induction']/'safety.log').read_text():
        raise ValueError('No actual unbounded induction success')
    config = (folders['induction']/'safety/config.sby').read_text()
    if 'mode prove' not in config or 'TRW_FIRST_ADDRESS_WITNESS' in config:
        raise ValueError('Safety is not the symbolic arbitrary-pause task')
    reachable = stages['witness']['proofs']['reachable']
    if reachable['status'] != 'PASS':
        raise ValueError('Missing native controller covers')
    verify_record(folders['witness']/'reachable', reachable)
    review_finite(folders['witness'])
    finite_path = folders['witness']/'finite_review.json'
    finite = json.loads(finite_path.read_text())
    if {c['native']['controller_bit'] for c in finite['covers'].values()} != {0, 1}:
        raise ValueError('Missing independently decoded ACK/NACK endpoints')
    diagnostic = stages['diagnostic']['proofs']['diagnostic']
    if diagnostic['status'] != 'PASS':
        raise ValueError('Missing reset-reachable native diagnostic')
    verify_record(folders['diagnostic']/'diagnostic', diagnostic)
    fixed = (folders['witness']/'reachable/src/service.sv').read_text()
    symbolic = (folders['induction']/'safety/src/service.sv').read_text()
    if symbolic.count('(* anyconst *) reg [7:0] address;') != 1 or symbolic.replace(
            '(* anyconst *) reg [7:0] address;', "wire [7:0] address=8'd161;", 1) != fixed:
        raise ValueError('Cover changes more than the matching address')
    if (folders['diagnostic']/'diagnostic/src/service.sv').read_text() != fixed:
        raise ValueError('Diagnostic graph differs from covered graph')
    # Rebuild the actual current generator without running a solver. Every
    # compiled slot/register/constant/ROM/RTL snapshot must match the proof.
    sys.path.insert(0, str(ROOT/'scripts'))
    from formal_i2c_native_controller import prepare
    rebuilt = ROOT/'build'/('native-controller-review-'+run)/'native'
    prepare(rebuilt)
    for name in safety['generated_inputs_sha256']:
        if sha(rebuilt/name) != sha(folders['induction']/'safety/src'/name):
            raise ValueError('Regenerated current native graph differs: '+name)
    controls = stages['controls']['mutation_controls']
    changes = {
        'corrupt_native_return': ('memory_data<=initial_word(memory_addr);', "memory_data<=initial_word(memory_addr) ^ 16'd1;"),
        'blocked_native_take': ('.in_avail(available[3:2])', '.in_avail({available[3] && !done,available[2]})'),
    }
    if set(controls) != set(changes):
        raise ValueError('Incomplete actual native design controls')
    for name, record in controls.items():
        if record['status'] != 'FAIL' or not record['witnesses_sha256']:
            raise ValueError('Missing actual native fault FAIL/VCD')
        folder = folders['controls']/name
        verify_record(folder, record)
        old, new = changes[name]
        if fixed.count(old) != 1 or (folder/'src/service.sv').read_text() != fixed.replace(old, new, 1):
            raise ValueError('Fault source changes an unrelated oracle or native input')
        for n in record['generated_inputs_sha256']:
            if n != 'service.sv' and sha(folder/'src'/n) != sha(folders['witness']/'reachable/src'/n):
                raise ValueError('Unrelated native control input differs')
    out = dict(ci_run=run, source_revision=base['source_revision'], source_sha256=base['source_sha256'],
        stage_receipt_sha256={s: sha(folders[s]/('stage-'+s+'.json')) for s in stages},
        finite_review_sha256=sha(finite_path), covers=finite['covers'],
        proofs=dict(safety=safety, reachable=reachable, diagnostic=diagnostic), mutation_controls=controls,
        decoder_source_sha256=dict(finite['decoder_source_sha256'], **{
            'scripts/ci/phase4_i2c_native_controller_accept.py': sha(Path(__file__)),
            'scripts/ci/phase4_i2c_read_byte_witness.py': sha(ROOT/'scripts/ci/phase4_i2c_read_byte_witness.py')}),
        unbounded_native_first_controller_accepted=True, whole_i2c_accepted=False, phase4_gate_complete=False,
        scope='Native compiled L1/literal read-only SRAM plus actual L0/fabric/U0/guard/owners/synchronizer through cold START/address/ACK/first FF/controller ACK or NACK consumed by L1. Symbolic pauses and controller choice under original digital schedule; no supplied memory reply or take. Initial FF, static configuration and no accepted-transfer reset. No second wire byte, STOP, warm/repeated/write/recovery or complete L5b acceptance.')
    output.write_text(json.dumps(out, indent=2)+'\n')
    print('Unbounded actual-native first-controller proof, both decoded covers, diagnostic and two real fault controls accepted')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', required=True)
    p.add_argument('--artifact-root', type=Path, default=ROOT/'build')
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    main(a.run, a.artifact_root, a.output)
