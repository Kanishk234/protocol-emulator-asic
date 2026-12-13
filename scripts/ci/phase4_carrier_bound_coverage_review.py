#!/usr/bin/env python3
"""Map the accepted carrier timer invariant to exact full-pin zero directions."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from phase4_coverage import ROOT, sha
from phase4_host_coverage_delta import counters

REMOTE = Path('/home/runner/work/protocol-emulator-asic/protocol-emulator-asic/candidate')
FULL_PARENT = ROOT/'docs/reports/phase4_bs_bound_review_49071933968.json'
STATUS_REVIEW = ROOT/'docs/reports/phase4_bs_status_coverage_review_49144281243.json'
BASELINE = ROOT/'build/cloud-fixed-coverage-48892549945'
DIRECTED = ROOT/'build/cloud-fixed-directed-48939293933/phase4-fixed-directed-pin-full'
TARGET = dict(f='src/trw_pin_tx.v', h='tb_pin.u_unit.u_tx', l='150', n='17',
              page='v_toggle/trw_pin_tx__F1_U1', t='toggle')


def main(acceptance_path, output_path):
    acceptance_path, output_path = Path(acceptance_path), Path(output_path)
    proof = json.loads(acceptance_path.read_text())
    if not proof.get('accepted') or proof.get('phase4_gate_complete'):
        raise ValueError('Missing accepted scoped carrier proof')
    parent = json.loads(FULL_PARENT.read_text())
    status = json.loads(STATUS_REVIEW.read_text())
    if parent['remaining_unresolved'] != 19 or status['full_pin_unresolved'] != 17:
        raise ValueError('Unexpected full-pin parent inventory')
    target_directions = []
    for direction in ('0->1', '1->0'):
        point = dict(TARGET, o='ct[24]:'+direction)
        if point not in parent['remaining_native_points']:
            raise ValueError('Carrier transition is absent from unresolved parent')
        if any(item.get('o') == point['o'] and item.get('h') == point['h']
               for item in status['newly_explained_full_pin']):
            raise ValueError('Carrier transition overlaps the BITSYNC status explanation')
        target_directions.append(point)

    baseline_inputs = json.loads((BASELINE/'inputs.json').read_text())
    baseline_campaign = json.loads((BASELINE/'campaign.json').read_text())
    directed_campaign = json.loads((DIRECTED/'campaign.json').read_text())
    if (baseline_inputs['source_revision'] != '7c75db9e36ae4ebc82633bd25b990f7ed64a2b21'
            or directed_campaign['candidate_revision'] != baseline_inputs['source_revision']):
        raise ValueError('Coverage baseline and directed overlay are not the same candidate')
    bound_sources = ['src/trw_pin_tx.v','src/trw_pin_cfg.v','src/trw_pin_unit.v',
                     'src/trw_defs.vh','test_internal/pin/Makefile','test_internal/pin/tb_pin.v']
    for name in bound_sources:
        expected = baseline_inputs['input_sha256'].get(name)
        if not expected or sha(ROOT/name) != expected:
            raise ValueError('Coverage candidate differs at carrier proof boundary: '+name)
        if parent['source_sha256'].get(name) and parent['source_sha256'][name] != expected:
            raise ValueError('Native zero inventory source differs: '+name)

    before = counters((BASELINE/'pin-full.dat').read_text(), REMOTE)
    after = counters((DIRECTED/'coverage.dat').read_text(), REMOTE)
    for point in target_directions:
        identity = tuple(sorted(point.items()))
        if identity not in before or identity not in after or before[identity] != 0 or after[identity] != 0:
            raise ValueError('Carrier transition is not an original and directed raw zero')

    output_path.write_text(json.dumps(dict(
        proof_acceptance_sha256=sha(acceptance_path),
        proof_sources=proof['source_sha256'],
        coverage_candidate_revision=baseline_inputs['source_revision'],
        baseline_ci_run=baseline_campaign['ci_run'], directed_ci_run=directed_campaign['ci_run'],
        baseline_dat_sha256=sha(BASELINE/'pin-full.dat'),
        directed_dat_sha256=sha(DIRECTED/'coverage.dat'),
        matching_native_boundary_sources={name:sha(ROOT/name) for name in bound_sources},
        explained_full_pin_directions=target_directions,
        baseline_and_directed_hits=dict.fromkeys(['ct[24]:0->1','ct[24]:1->0'],0),
        full_pin_unresolved_before=17, full_pin_unresolved_after=15,
        chip_unresolved_unchanged=1367, newly_exercised=0, raw_counters_modified=False,
        reviewer_sha256=sha(Path(__file__)),
        phase4_gate_complete=False,
        scope='Exact FULL=1 U0 TX component hierarchy only. The unbounded native TX invariant under the coherent P-G25 carrier predicate explains two original zero directions. No hit is added and no chip hierarchy credit is transferred; functional coverage and Phase4 remain open.'
    ), indent=2)+'\n')
    print('Carrier timer coverage mapping: full-pin 17->15; chip unchanged at 1367; zero new hits')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--acceptance', type=Path, default=ROOT/'docs/reports/phase4_carrier_bound_acceptance_local.json')
    parser.add_argument('--output', type=Path, default=ROOT/'docs/reports/phase4_carrier_bound_coverage_review.json')
    args = parser.parse_args()
    main(args.acceptance, args.output)
