"""Review fresh directed native counters against the exact fixed baseline."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
from phase4_coverage import ROOT, sha, validate_xml
from phase4_host_coverage_delta import counters, compare
from phase4_component_coverage_review import review as component_review
import phase4_lean_constant_review as lean
import phase4_full_pin_constant_review as full
import phase4_lane_constant_review as lane
import phase4_lean_state_review as lean_state
import phase4_chip_state_review as chip_state
import phase4_chip_lean_constant_review as chip_lean
from phase4_i2c_read_byte_witness import verify_record


def main(baseline, directed, candidate, output, groups=None, state_proof=None):
    baseline, directed, candidate = map(Path, [baseline, directed, candidate])
    output = Path(output)
    output.unlink(missing_ok=True)
    manifest = json.loads((baseline/'combined-report.json').read_text())
    baseline_campaign = json.loads((baseline/'campaign.json').read_text())
    if baseline_campaign['report_sha256'] != sha(baseline/'combined-report.json'):
        raise ValueError('Changed baseline report')
    for name, digest in manifest['source_sha256'].items():
        if sha(candidate/name) != digest:
            raise ValueError('Changed candidate input: '+name)
    helper_names = ['phase4_fixed_directed_review.py', 'phase4_coverage.py',
                    'phase4_host_coverage_delta.py', 'phase4_component_coverage_review.py',
                    'phase4_lean_constant_review.py', 'phase4_full_pin_constant_review.py',
                    'phase4_lane_constant_review.py', 'phase4_lean_state_review.py',
                    'phase4_chip_state_review.py', 'phase4_chip_lean_constant_review.py',
                    'phase4_i2c_read_byte_witness.py']
    for name in helper_names[1:]:
        if sha(ROOT/'scripts/ci'/name) != sha(candidate/'scripts/ci'/name):
            raise ValueError('Changed source-rule helper: '+name)
    rules = {}
    # Recheck rule anchors against the candidate, rather than the RX-only
    # research tree. Classifiers themselves are exact native-identity functions.
    for group, module in [('pin-full', full), ('pin-lean', lean), ('lane', lane)]:
        previous = module.ROOT
        try:
            module.ROOT = candidate
            rules[group] = module.rules()
        finally:
            module.ROOT = previous
    remote = Path('/home/runner/work/protocol-emulator-asic/protocol-emulator-asic/candidate')
    proof_binding = None
    if state_proof is not None:
        state_proof = Path(state_proof)
        proof_path = ROOT/'docs/reports/phase4_lean_disabled_state.json'
        proof = json.loads(proof_path.read_text())
        lean_state.validate_proof(proof)
        if sha(state_proof/'result.json') != sha(proof_path):
            raise ValueError('Changed accepted disabled-state proof')
        for name, digest in proof['source_sha256'].items():
            if sha(candidate/name) != digest:
                raise ValueError('Changed candidate disabled-state proof source')
        for section in ['proofs', 'mutation_controls']:
            for task, record in proof[section].items():
                verify_record(state_proof/task, record)
                if (state_proof/task/'status').read_text().split()[0] != record['status']:
                    raise ValueError('Changed disabled-state status')
        if 'Property proved.' not in (state_proof/'safety.log').read_text():
            raise ValueError('Missing unbounded disabled-state proof')
        proof_binding = dict(receipt_sha256=sha(proof_path), source_sha256=proof['source_sha256'],
                             raw_logs_and_witnesses_rechecked=True)
    # Source rules map only exact native lean aggregate identities. Never
    # expand wildcard groups into per-instance hits or import component hits.
    previous_context = [(m, m.ROOT) for m in [lean, chip_state, chip_lean]]
    try:
        for m, _ in previous_context:
            m.ROOT = candidate
        chip_lean.context()
    finally:
        for m, root in previous_context:
            m.ROOT = root
    lean_raw = counters((baseline/'pin-lean.dat').read_text(), remote)
    known_constants = {key: lean.classify(dict(key), rules['pin-lean']) for key, hit in lean_raw.items()
                       if not hit and lean.classify(dict(key), rules['pin-lean']) != 'unresolved'}
    known_states = {chip_state.normalized(key) for key, hit in lean_raw.items()
                    if not hit and lean_state.classify(dict(key))}
    results, bindings, runs = {}, {}, set()
    selected = list(manifest['test_runs']) if groups is None else groups
    if not selected or len(set(selected)) != len(selected) or any(n not in manifest['test_runs'] for n in selected):
        raise ValueError('Invalid directed review groups')
    for group in selected:
        folder = directed/('phase4-fixed-directed-'+group)
        receipt = json.loads((folder/'campaign.json').read_text())
        inputs = json.loads((folder/'inputs.json').read_text())
        if (inputs['input_sha256'] != manifest['source_sha256']
                or inputs['source_revision'] not in manifest['source_revisions']
                or receipt['candidate_revision'] != inputs['source_revision']
                or receipt['group'] != group
                or receipt['verilator_version'] != baseline_campaign['verilator_version']):
            raise ValueError('Directed/baseline source identity differs: '+group)
        runs.add(receipt['ci_run'])
        runner = subprocess.check_output(['git', 'show', receipt['orchestration_revision']+
            ':scripts/ci/phase4_directed_coverage_campaign.py'], cwd=ROOT)
        import hashlib
        if hashlib.sha256(runner).hexdigest() != receipt['runner_sha256']:
            raise ValueError('Directed orchestration identity differs')
        for name, digest in receipt['artifact_sha256'].items():
            if Path(name).name != name or sha(folder/name) != digest:
                raise ValueError('Changed directed artifact: '+name)
            if name.endswith('.json') and name != 'inputs.json':
                witness = json.loads((folder/name).read_text())
                if not witness.get('source_sha256') or any(manifest['source_sha256'].get(n) != h
                        for n, h in witness['source_sha256'].items()):
                    raise ValueError('Changed directed witness inputs: '+name)
        count = validate_xml(folder/'results.xml', {tuple(c) for c in receipt['expected_tests']})
        if count != receipt['tests'] or receipt['failures'] != 0 or receipt['skips'] != 0:
            raise ValueError('Incomplete directed inventory')
        path = baseline/(group+'.dat')
        if sha(path) != manifest['artifact_sha256'][path.name]:
            raise ValueError('Changed baseline counters')
        old = counters(path.read_text(), remote)
        new = counters((folder/'coverage.dat').read_text(), remote)
        delta = compare(old, new)
        for key, hit in old.items():
            meta = dict(key)
            source_zero = group == 'pin-lean' and key in known_constants
            proof_zero = bool(proof_binding and group == 'pin-lean' and lean_state.classify(meta))
            if group == 'chip':
                source_zero = bool(chip_lean.lookup(key, known_constants))
                proof_zero = bool(proof_binding and meta.get('h') == chip_state.GROUP
                                  and chip_state.normalized(key) in known_states)
            if (source_zero or proof_zero) and (hit or new[key]):
                raise ValueError('Observed direction contradicts source/proof explanation')
        if group in ['host', 'pins']:
            result = component_review(group, old, {'fresh_directed': new})
        else:
            classes = Counter()
            for key, hits in old.items():
                if hits:
                    continue
                meta = dict(key)
                if new[key]:
                    reason = 'observed_fresh_directed'
                elif group == 'pin-full':
                    reason = full.classify(meta, rules[group])
                elif group == 'pin-lean':
                    reason = lean.classify(meta, rules[group])
                    if reason == 'unresolved' and proof_binding and lean_state.classify(meta):
                        reason = 'native_reset_state_proof'
                elif group == 'lane':
                    reason = lane.classify(meta)
                else:
                    reason = chip_lean.lookup(key, known_constants) or 'unresolved'
                    if (reason == 'unresolved' and proof_binding and meta.get('h') == chip_state.GROUP
                            and chip_state.normalized(key) in known_states):
                        reason = 'native_reset_state_proof'
                classes[reason] += 1
            result = dict(**delta, classifications=dict(classes), remaining_unresolved=classes['unresolved'])
        result['passing_directed_tests'] = count
        results[group] = result
        bindings[group] = dict(receipt_sha256=sha(folder/'campaign.json'),
            artifacts_sha256=receipt['artifact_sha256'], baseline_raw_sha256=sha(path),
            orchestration_revision=receipt['orchestration_revision'], runner_sha256=receipt['runner_sha256'],
            verilator_version=receipt['verilator_version'])
        print(group, result['classifications'], flush=True)
    if len(runs) != 1:
        raise ValueError('Mixed directed campaign runs')
    record = dict(ci_run=runs.pop(), candidate_revisions=manifest['source_revisions'],
        baseline_receipt_sha256=sha(baseline/'combined-report.json'),
        reviewer_sha256={n: sha(ROOT/'scripts/ci'/n) for n in helper_names},
        source_rules=rules, disabled_state_proof=proof_binding, runs=results, evidence=bindings,
        scope='Fresh exact native-identity comparisons on fixed hardware; original counters retained. Source/fixture explanations are not hits. No historical directed credit, pooling between benches, per-instance wildcard claim or whole coverage gate acceptance.',
        phase4_gate_complete=False)
    output.write_text(json.dumps(record, indent=2)+'\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', type=Path, required=True)
    p.add_argument('--directed', type=Path, required=True)
    p.add_argument('--candidate', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--groups', nargs='+')
    p.add_argument('--state-proof', type=Path)
    a = p.parse_args()
    main(a.baseline, a.directed, a.candidate, a.output, a.groups, a.state_proof)
