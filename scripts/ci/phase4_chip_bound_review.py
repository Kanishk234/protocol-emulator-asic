"""Explain exact chip aggregate zeros from checked native identities and bounds."""
import argparse
import json
from pathlib import Path
from phase4_coverage import ROOT,sha
from phase4_host_coverage_delta import counters,compare
from phase4_fixed_directed_review import main as parent_review
from phase4_rx_framing_accept import main as framing_review
from phase4_pin_identity_addendum import rules as identity_rules,classify as identity_classify
from phase4_pin_bound_review import anchors as bound_anchors,classify as bound_classify
import phase4_full_pin_constant_review as full
import phase4_lean_constant_review as lean
import phase4_chip_lean_constant_review as chip_lean
import phase4_chip_state_review as chip_state
import phase4_lean_state_review as state

# These are exact native aggregate identities, not patterns expanded into units.
ALIASES={
 ('src/trw_pin_bs.v','tb_chip.u_chip.g_unit[0].u_unit.g_bs.u_bs','v_toggle/trw_pin_bs__U1_UB1'):('pin-full','bs'),
 ('src/trw_pin_rx.v','tb_chip.u_chip.g_unit[*].u_unit.u_rx','v_toggle/trw_pin_rx'):('pin-full','rx'),
 ('src/trw_pin_tx.v','tb_chip.u_chip.g_unit[0].u_unit.u_tx','v_toggle/trw_pin_tx__F1_U1'):('pin-full','tx'),
 ('src/trw_pin_tx.v','tb_chip.u_chip.g_unit[*].u_unit.u_tx','v_toggle/trw_pin_tx__U1'):('pin-lean','tx'),
 ('src/trw_pin_unit.v','tb_chip.u_chip.g_unit[0].u_unit','v_toggle/trw_pin_unit__pi1'):('pin-full','unit'),
 ('src/trw_pin_unit.v','tb_chip.u_chip.g_unit[*].u_unit','v_toggle/trw_pin_unit__UB1_U1_UC1_UD1'):('pin-lean','unit')}


def classify(meta,reviewed):
    alias=ALIASES.get((meta['f'],meta.get('h'),meta.get('page')))
    if not alias:return None
    group,scope=alias;ordinary=dict(meta)
    if scope in full.SCOPES:
        ordinary['h'],ordinary['page']=full.SCOPES[scope][1:]
        result=full.classify(ordinary,reviewed)
        if result!='unresolved':return result
    mapped=dict(meta)
    if scope=='rx':mapped['h'],mapped['page']=full.SCOPES['rx'][1:]
    elif group=='pin-lean':mapped['h'],mapped['page']=lean.SCOPES[scope][1:]
    elif scope=='tx':mapped['h']='tb_pin.u_unit.u_tx';mapped['page']='v_toggle/trw_pin_tx__F1_U1'
    else:mapped['h'],mapped['page']=full.SCOPES[scope][1:]
    return identity_classify(group,mapped) or bound_classify(group,mapped)


def main(baseline,directed,candidate,state_proof,rx_artifacts,output):
    baseline,directed,candidate,state_proof,rx_artifacts,output=map(Path,[baseline,directed,candidate,state_proof,rx_artifacts,output])
    output.unlink(missing_ok=True)
    parent_path=ROOT/'docs/reports/phase4_fixed_directed_review_48939293933.json';parent=json.loads(parent_path.read_text())
    reproduced=ROOT/'build/chip-bound-parent.json'
    parent_review(baseline,directed,candidate,reproduced,['chip'],state_proof)
    actual=json.loads(reproduced.read_text())
    if actual['runs']['chip']!=parent['runs']['chip'] or actual['evidence']['chip']!=parent['evidence']['chip']:
        raise ValueError('Fresh chip parent does not reproduce')
    checked=ROOT/'build/chip-bound-rx-proof.json';framing_review(rx_artifacts,checked)
    accepted=ROOT/'docs/reports/phase4_rx_framing_acceptance_49042540358.json'
    if json.loads(checked.read_text())!=json.loads(accepted.read_text()):raise ValueError('Native framing acceptance differs')
    identity=identity_rules(candidate);bounds=bound_anchors(candidate)
    previous=[(m,m.ROOT) for m in [full,lean,chip_lean,chip_state]]
    try:
        for m,_ in previous:m.ROOT=candidate
        reviewed=full.rules();lean_rules=chip_lean.context()
    finally:
        for m,root in previous:m.ROOT=root
    remote=Path('/home/runner/work/protocol-emulator-asic/protocol-emulator-asic/candidate')
    old=counters((baseline/'chip.dat').read_text(),remote)
    new=counters((directed/'phase4-fixed-directed-chip/coverage.dat').read_text(),remote);compare(old,new)
    raw_lean=counters((baseline/'pin-lean.dat').read_text(),remote)
    known={key:lean.classify(dict(key),lean_rules) for key,hit in raw_lean.items() if not hit and lean.classify(dict(key),lean_rules)!='unresolved'}
    states={chip_state.normalized(key) for key,hit in raw_lean.items() if not hit and state.classify(dict(key))}
    explained=[];remaining=[];before=0
    for key,hit in old.items():
        meta=dict(key)
        if hit:continue
        reason=classify(meta,reviewed)
        if reason and new[key]:raise ValueError('Observed chip point contradicts new invariant: '+str(meta))
        if new[key] or chip_lean.lookup(key,known) or (meta['h']==chip_state.GROUP and chip_state.normalized(key) in states):continue
        before+=1
        if reason:explained.append(dict(native_identity=meta,reason=reason))
        else:remaining.append(meta)
    if before!=parent['runs']['chip']['remaining_unresolved'] or before!=len(explained)+len(remaining):
        raise ValueError('Chip native zero inventory does not reconcile')
    inputs=['src/trw_chip.v','src/trw_pin_unit.v','src/trw_pin_rx.v','src/trw_pin_tx.v','src/trw_pin_bs.v','src/trw_pin_cfg.v','src/trw_defs.vh','test_internal/chip/tb_chip.v']
    helpers=['phase4_chip_bound_review.py','phase4_fixed_directed_review.py','phase4_pin_identity_addendum.py','phase4_pin_bound_review.py','phase4_full_pin_constant_review.py','phase4_chip_lean_constant_review.py','phase4_chip_state_review.py','phase4_rx_framing_accept.py']
    output.write_text(json.dumps(dict(parent_receipt_sha256=sha(parent_path),reproduced_parent_sha256=sha(reproduced),
        source_sha256={n:sha(candidate/n) for n in inputs},reviewer_sha256={n:sha(ROOT/'scripts/ci'/n) for n in helpers},
        rules=dict(identity=identity,bounds=bounds),framing_acceptance_sha256=sha(accepted),
        previous_unresolved=before,additional_explained=len(explained),remaining_unresolved=len(remaining),
        newly_exercised=0,baseline_zero_directions=3800,explained_native_points=explained,
        phase4_gate_complete=False,scope='Exact native chip aggregate source/proof explanations only. Checked FULL/cache/FRAC/reset/config mappings; universal ordinary-RX invariants apply to the shared RX aggregate. Count each wildcard native record once, infer no per-instance hits, import no component traffic and preserve all original counters/denominators. Not whole coverage closure.'),indent=2)+'\n')
    print('Chip aggregate:',before,'unresolved ->',len(remaining),';',len(explained),'new source/proof explanations;0 new hits')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['baseline','directed','candidate','state-proof','rx-artifacts','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();main(a.baseline,a.directed,a.candidate,a.state_proof,a.rx_artifacts,a.output)
