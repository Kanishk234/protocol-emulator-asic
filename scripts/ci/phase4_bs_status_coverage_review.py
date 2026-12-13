"""Map the accepted native st_third invariant to exact full-pin/chip zeros."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from phase4_coverage import ROOT, sha
from phase4_host_coverage_delta import counters, compare
from phase4_chip_bs_bound_review import anchors as chip_anchors


FULL_PARENT = ROOT / 'docs/reports/phase4_bs_bound_review_49071933968.json'
CHIP_PARENT = ROOT / 'docs/reports/phase4_chip_bs_bound_review_48892549945.json'
CHIP_AGGREGATE_PARENT = ROOT / 'docs/reports/phase4_chip_bound_review_48892549945.json'
TARGET = 'st_third'
FULL_SCOPE = ('src/trw_pin_bs.v', 'tb_pin.u_unit.g_bs.u_bs', 'v_toggle/trw_pin_bs__U1_UB1')
CHIP_SCOPE = ('src/trw_pin_bs.v', 'tb_chip.u_chip.g_unit[0].u_unit.g_bs.u_bs',
              'v_toggle/trw_pin_bs__U1_UB1')
DIRECTIONS = ['0->1', '1->0']
REMOTE = Path('/home/runner/work/protocol-emulator-asic/protocol-emulator-asic/candidate')


def signal(meta):
    return meta.get('o', '').rsplit(':', 1)[0]


def main(baseline, directed, candidate, proof_acceptance, output):
    baseline, directed, candidate = map(Path, [baseline, directed, candidate])
    proof_acceptance, output = Path(proof_acceptance), Path(output)
    output.unlink(missing_ok=True)
    proof = json.loads(proof_acceptance.read_text())
    if not proof.get('accepted') or proof.get('phase4_gate_complete'):
        raise ValueError('Missing independently accepted scoped proof')
    if proof.get('property', '').split(' ', 1)[0] != TARGET:
        raise ValueError('Proof does not establish st_third')
    # The coverage run is from the frozen 7c75db9e candidate; the proof was
    # run later on d9eb25f6. Bind the actual RTL/configuration sources across
    # those revisions while the proof receipt independently binds its scripts.
    for name in ['src/trw_pin_bs.v', 'src/trw_defs.vh', 'src/trw_assert.vh']:
        if sha(candidate / name) != proof['source_sha256'].get(name):
            raise ValueError('Different native RTL source between proof and coverage: ' + name)

    full_parent, chip_parent = json.loads(FULL_PARENT.read_text()), json.loads(CHIP_PARENT.read_text())
    aggregate_parent = json.loads(CHIP_AGGREGATE_PARENT.read_text())
    full_points = [point for point in full_parent['remaining_native_points']
                   if signal(point) == TARGET]
    if len(full_points) != 2 or {p['o'].rsplit(':', 1)[-1] for p in full_points} != set(DIRECTIONS):
        raise ValueError('Full-pin unresolved st_third inventory changed')
    if any((p.get('f'), p.get('h'), p.get('page')) != FULL_SCOPE for p in full_points):
        raise ValueError('Full-pin st_third hierarchy identity changed')
    if full_parent['remaining_unresolved'] != 19:
        raise ValueError('Unexpected full-pin parent accounting')
    if any(full_parent['source_sha256'].get(name) != proof['source_sha256'].get(name)
           for name in ['src/trw_pin_bs.v', 'src/trw_defs.vh', 'src/trw_assert.vh']):
        raise ValueError('Full-pin proof source does not match current review')

    baseline_manifest = json.loads((baseline / 'combined-report.json').read_text())
    baseline_inputs = json.loads((baseline / 'inputs.json').read_text())
    if sha(baseline / 'chip.dat') != chip_parent['baseline_sha256']:
        raise ValueError('Chip baseline differs from accepted parent')
    chip_data = directed / 'phase4-fixed-directed-chip'
    if sha(chip_data / 'coverage.dat') != chip_parent['directed_sha256']:
        raise ValueError('Chip directed counters differ from accepted parent')
    directed_inputs = json.loads((chip_data / 'inputs.json').read_text())
    directed_campaign = json.loads((chip_data / 'campaign.json').read_text())
    if (directed_inputs['source_revision'] != baseline_inputs['source_revision']
            or directed_campaign['candidate_revision'] != baseline_inputs['source_revision']):
        raise ValueError('Baseline/directed coverage candidate revision differs')
    for name, digest in baseline_manifest['source_sha256'].items():
        if sha(candidate / name) != digest:
            raise ValueError('Coverage candidate differs from fresh baseline: ' + name)
    if chip_parent['remaining_unresolved'] != 1369 or aggregate_parent['remaining_unresolved'] != 1375:
        raise ValueError('Unexpected chip parent accounting')
    chip_anchors(candidate, proof)

    old = counters((baseline / 'chip.dat').read_text(), REMOTE)
    new = counters((chip_data / 'coverage.dat').read_text(), REMOTE)
    compare(old, new)
    chip_points = []
    for key, hits in old.items():
        meta = dict(key)
        if (meta.get('f'), meta.get('h'), meta.get('page')) != CHIP_SCOPE or signal(meta) != TARGET:
            continue
        direction = meta['o'].rsplit(':', 1)[-1]
        if direction not in DIRECTIONS or hits != 0 or new[key] != 0:
            raise ValueError('Unexpected exercised or malformed chip status point')
        chip_points.append(meta)
    if len(chip_points) != 2 or {p['o'].rsplit(':', 1)[-1] for p in chip_points} != set(DIRECTIONS):
        raise ValueError('Chip U0 st_third counter inventory changed')
    prior_explained = (aggregate_parent['explained_native_points'] +
                       chip_parent['explained_native_points'])
    if any((p.get('h') == CHIP_SCOPE[1] and signal(p) == TARGET) for p in prior_explained):
        raise ValueError('st_third was already counted in a previous source explanation')

    sources = {name: sha(candidate / name) for name in [
        'src/trw_pin_bs.v', 'src/trw_pin_unit.v', 'src/trw_chip.v', 'src/trw_defs.vh']}
    record = dict(proof_acceptance_sha256=sha(proof_acceptance),
        coverage_candidate_revision=baseline_inputs['source_revision'],
        coverage_ci_run=directed_campaign['ci_run'],
        full_parent_sha256=sha(FULL_PARENT), chip_parent_sha256=sha(CHIP_PARENT),
        chip_aggregate_parent_sha256=sha(CHIP_AGGREGATE_PARENT),
        baseline_receipt_sha256=sha(baseline / 'combined-report.json'),
        baseline_sha256=sha(baseline / 'chip.dat'),
        directed_sha256=sha(chip_data / 'coverage.dat'), source_sha256=sources,
        reviewer_sha256=sha(Path(__file__)),
        newly_explained_full_pin=full_points, full_pin_unresolved=17,
        newly_explained_chip=chip_points, chip_unresolved=1367,
        newly_exercised=0, original_counters_changed=False, phase4_gate_complete=False,
        scope='The accepted arbitrary-static-configuration native PDR bound proves st_third never asserts after reset. Exact FULL component hierarchy and U0 chip hierarchy are mapped; two transition directions per scope move from unresolved to proof-explained with zero new hits. No st_second exclusion, chip-wide theorem, or overall coverage/L5b closure.')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(record, indent=2) + '\n')
    print('BITSYNC status coverage mapping: full-pin 19->17, chip 1369->1367; zero new hits')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['baseline', 'directed', 'candidate', 'proof-acceptance', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    main(args.baseline, args.directed, args.candidate, args.proof_acceptance, args.output)
