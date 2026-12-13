"""Apply universal native BITSYNC bounds to exact U0 chip counter records."""
import argparse
import json
from pathlib import Path
from phase4_coverage import ROOT,sha
from phase4_host_coverage_delta import counters,compare
from phase4_chip_bound_review import main as parent_review,classify as previous_classify
from phase4_bs_retained_accept import main as proof_review
from phase4_bs_bound_review import anchors,classify as component_classify
from phase4_full_pin_constant_review import SCOPES
import phase4_full_pin_constant_review as full
import phase4_chip_state_review as chip_state
from phase4_chip_lean_constant_review import lookup

INSTANCE=('src/trw_pin_bs.v','tb_chip.u_chip.g_unit[0].u_unit.g_bs.u_bs','v_toggle/trw_pin_bs__U1_UB1')


def classify(meta):
    if (meta['f'],meta.get('h'),meta.get('page'))!=INSTANCE:return None
    mapped=dict(meta);mapped['h'],mapped['page']=SCOPES['bs'][1:]
    return component_classify(mapped)


def main(a):
    output=Path(a.output);output.unlink(missing_ok=True);candidate=Path(a.candidate)
    parent_path=ROOT/'docs/reports/phase4_chip_bound_review_48892549945.json';parent=json.loads(parent_path.read_text())
    reproduced=ROOT/'build/chip-bs-parent-review.json'
    parent_review(a.baseline,a.directed,candidate,a.state_proof,a.rx_artifacts,reproduced)
    if json.loads(reproduced.read_text())!=parent:raise ValueError('Accepted chip baseline/source/proof parent does not reproduce')
    checked=ROOT/'build/chip-bs-proof-review.json';proof_review(a.bs_artifacts,checked)
    accepted=ROOT/'docs/reports/phase4_bs_retained_acceptance_49071933968.json';proof=json.loads(accepted.read_text())
    if json.loads(checked.read_text())!=proof:raise ValueError('Native BS proof acceptance does not reproduce')
    sources=anchors(candidate,proof)
    previous=chip_state.ROOT
    try:chip_state.ROOT=candidate;chip_state.check_context()
    finally:chip_state.ROOT=previous
    previous=full.ROOT
    try:full.ROOT=candidate;rules=full.rules()
    finally:full.ROOT=previous
    remote=Path('/home/runner/work/protocol-emulator-asic/protocol-emulator-asic/candidate')
    baseline=Path(a.baseline)/'chip.dat';directed=Path(a.directed)/'phase4-fixed-directed-chip/coverage.dat'
    old=counters(baseline.read_text(),remote);new=counters(directed.read_text(),remote);compare(old,new)
    prior={tuple(sorted(r['native_identity'].items())) for r in parent['explained_native_points']}
    explained=[]
    for key,hit in old.items():
        meta=dict(key);reason=classify(meta)
        if not reason:continue
        if hit or new[key]:raise ValueError('Observed chip point contradicts native BS theorem')
        # Earlier chip explanations only add lean aliases and native TX state;
        # this exact U0 BS identity belongs to neither scope. Recheck the latest
        # parent classifier and explanation set to prevent duplicate credit.
        if (key in prior or previous_classify(meta,rules) or lookup(key,{})
                or meta['h']==chip_state.GROUP):raise ValueError('Overlapping prior chip explanation')
        explained.append(dict(native_identity=meta,reason=reason))
    if len(explained)!=6:raise ValueError('Different six-point native chip BS inventory')
    sources.update({n:sha(candidate/n) for n in ['src/trw_chip.v','test_internal/chip/tb_chip.v']})
    output.write_text(json.dumps(dict(parent_receipt_sha256=sha(parent_path),reproduced_parent_sha256=sha(reproduced),
        proof_acceptance_sha256=sha(accepted),source_sha256=sources,previous_unresolved=parent['remaining_unresolved'],
        additional_explained=len(explained),remaining_unresolved=parent['remaining_unresolved']-len(explained),
        newly_exercised=0,baseline_zero_directions=parent['baseline_zero_directions'],explained_native_points=explained,
        baseline_sha256=sha(baseline),directed_sha256=sha(directed),reviewer_sha256=sha(Path(__file__)),phase4_gate_complete=False,
        scope='Six exact native U0 chip BS counter directions follow universal reset-qualified static-configuration retained-word/count and queue-exclusion theorem. Exact full/cache/config/reset wiring checked. No component traffic imported, wildcard expansion or new hit; original counters/denominators retained. Not chip coverage closure or whole-chip theorem.'),indent=2)+'\n')
    print('Chip:',parent['remaining_unresolved'],'->',parent['remaining_unresolved']-len(explained),'unresolved;6 proof explanations;0 new hits')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['baseline','directed','candidate','state-proof','rx-artifacts','bs-artifacts','output']:p.add_argument('--'+n,type=Path,required=True)
    main(p.parse_args())
