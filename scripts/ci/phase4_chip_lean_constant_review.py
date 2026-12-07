"""Review exact chip lean constant groups using checked mask/parameter wiring."""
import json
from collections import Counter
from phase4_coverage import ROOT,sha
from phase4_host_coverage_delta import counters,compare
from phase4_chip_state_review import check_context,normalized
from phase4_chip_lane_config_coverage import review as prior_review
from phase4_lean_state_review import validate_proof,classify as state_classify
import phase4_lean_constant_review as lean

# The module parameter order changes the printed page suffix between these
# two independently compiled native benches. Only this exact alias is allowed;
# all source location, signal, width/direction metadata must still match.
CONTEXTS={
 'tb_chip.u_chip.g_unit[*].u_cfg':('cfg','v_toggle/trw_pin_cfg__F0'),
 'tb_chip.u_chip.g_unit[*].u_unit':('unit','v_toggle/trw_pin_unit__UB1_U1_UC1_UD1'),
 'tb_chip.u_chip.g_unit[*].u_unit.u_tx':('tx','v_toggle/trw_pin_tx__U1'),
}
EXTRA=['scripts/ci/phase4_chip_lean_constant_review.py','scripts/ci/test_phase4_chip_lean_constant_review.py',
       'scripts/ci/phase4_chip_state_review.py','scripts/ci/phase4_chip_lane_config_coverage.py']


def context():
    check_context(); reviewed=lean.rules()
    text=(ROOT/'src/trw_chip.v').read_text()
    for anchor in [
        'trw_pin_cfg #(.FULL (FULL)) u_cfg (',
        '.cfg (cfg), .carrier_active (carrier_active), .bitsync_active (bitsync_active), .sample_delta (sample_delta), .restart (restart)',
        'wire bitsync_next = (FULL != 0) &&',
        '.carrier_active (carrier_active), .bitsync_active (bitsync_active), .bitsync_next(bitsync_next), .sample_delta (sample_delta), .pads (pads)',
    ]:
        if text.count(anchor)!=1:raise ValueError('Changed chip lean constant connection: '+anchor)
    return reviewed


def lookup(identity,known):
    meta=dict(identity);scope=CONTEXTS.get(meta.get('h'))
    if not scope or meta.get('page')!=scope[1]:return None
    meta['h']=lean.SCOPES[scope[0]][1];meta['page']=lean.SCOPES[scope[0]][2]
    return known.get(tuple(sorted(meta.items())))


def review(old,pin,lane,known,states):
    result=prior_review(old,pin,lane,states);classes=Counter()
    for key,value in old.items():
        reason=lookup(key,known)
        if not reason:continue
        if value or pin[key] or lane[key]:raise ValueError('Observed counter contradicts constant explanation')
        if dict(key).get('h')=='tb_chip.u_chip.g_unit[*].u_unit.u_tx' and normalized(key) in states:raise ValueError('Overlapping state/source explanation')
        classes[reason]+=1
    result.update(aggregate_constant_explanations=sum(classes.values()),
        constant_explanations_by_rule=dict(sorted(classes.items())),
        remaining_unreviewed_zeros=result['remaining_unreviewed_zeros']-sum(classes.values()))
    if result['remaining_unreviewed_zeros']<0:raise ValueError('Invalid review accounting')
    return result


def main():
    output=ROOT/'build/phase4-chip-lean-constant-review.json';output.unlink(missing_ok=True)
    prior_path=ROOT/'docs/reports/phase4_chip_lane_config_coverage.json';prior=json.loads(prior_path.read_text())
    if prior['reviewer_sha256']!=sha(ROOT/'scripts/ci/phase4_chip_lane_config_coverage.py'):raise ValueError('Changed prior reviewer')
    lean_path=ROOT/'docs/reports/phase4_lean_constant_review.json';receipt=json.loads(lean_path.read_text())
    for data in [prior,receipt]:
        for name,digest in data['source_sha256'].items():
            if sha(ROOT/name)!=digest:raise ValueError('Changed reviewed source: '+name)
    for name,digest in prior['artifact_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed prior raw evidence: '+name)
    names=set(prior['source_sha256'])|set(receipt['source_sha256'])|set(EXTRA)
    before={name:sha(ROOT/name) for name in sorted(names)}
    reviewed=context();raw_lean=ROOT/'build/phase4-coverage/pin-lean.dat'
    if sha(raw_lean)!=receipt['raw_sha256']:raise ValueError('Changed native lean raw')
    native=counters(raw_lean.read_text())
    known={key:lean.classify(dict(key),reviewed) for key,value in native.items() if not value and lean.classify(dict(key),reviewed)!='unresolved'}
    if len(known)!=695:raise ValueError('Unexpected exact lean source explanations')
    proof_path=ROOT/'docs/reports/phase4_lean_disabled_state.json';validate_proof(json.loads(proof_path.read_text()))
    states={normalized(key) for key,value in native.items() if not value and state_classify(dict(key))}
    paths=[ROOT/'build/phase4-coverage/chip.dat',ROOT/'build/phase4-chip-config/chip.dat',ROOT/'build/phase4-chip-lane-config/chip.dat']
    result=review(*(counters(path.read_text()) for path in paths),known,states)
    if before!={name:sha(ROOT/name) for name in before}:raise ValueError('Changed review sources')
    result.update(source_sha256=before,artifact_sha256=prior['artifact_sha256'],
        prior_review_sha256=sha(prior_path),lean_source_review_sha256=sha(lean_path),lean_proof_sha256=sha(proof_path),
        raw_lean_sha256=sha(raw_lean),reviewer_sha256=sha(__file__),
        scope='Exact chip FULL=0 cfg/unit/TX native groups with checked mask/cache/parameter wiring. One explicit unit specialization-page alias, all other metadata exact. Aggregate records counted once. Source explanations only, no new hits or per-instance coverage; raw counters retained.',phase4_gate_complete=False)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({name:result[name] for name in ['observed_union','aggregate_proof_explanations','aggregate_constant_explanations','constant_explanations_by_rule','remaining_unreviewed_zeros']},indent=2))


if __name__=='__main__':main()
