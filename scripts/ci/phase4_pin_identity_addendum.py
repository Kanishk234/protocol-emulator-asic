"""Review additional exact pin toggle identities without changing raw coverage."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from phase4_coverage import ROOT, sha
from phase4_host_coverage_delta import counters, compare
from phase4_fixed_directed_review import main as review_directed
import phase4_lean_constant_review as lean
import phase4_lean_state_review as state
import phase4_full_pin_constant_review as full


def rules(candidate):
    # Reuse the reviewed RX DATA/EVENT and open-drain/load Boolean anchors.
    previous=full.ROOT
    try:
        full.ROOT=candidate
        original=full.rules()
    finally:
        full.ROOT=previous
    texts={name:re.sub(r'\s+','',(candidate/name).read_text()) for name in
           ['src/trw_pin_tx.v','src/trw_pin_unit.v','src/trw_pin_cfg.v','test_internal/pin/tb_pin.v']}
    required={
        'src/trw_pin_tx.v':[
            "wire[11:0]h_d=(c_lvl||c_oe)?{1'b0,arg[10:0]}:(c_gap||c_smp)?arg:12'd0;",
            "wire[16:0]q_sub_m1=17'h1ffff-{5'd0,h_d};",
            "regcarrier_active_q;always@(posedgeclk)beginif(!rst_n)carrier_active_q<=1'b0;elsecarrier_active_q<=carrier_active;end"],
        'src/trw_pin_cfg.v':["endelsebegin:g_no_carrier_activeassigncarrier_active=1'b0;end"],
        'src/trw_pin_unit.v':[
            '.carrier_active(carrier_active)',
            "endelsebegin:g_nobsassignload_b=1'b0;assignovr_b=1'b0;assigntag_b=2'd0;",
            'assignrx_tag=load_h?tag_h:tag_b;'],
        'test_internal/pin/tb_pin.v':['parameterFULL=0,','.carrier_active(carrier_active)']}
    for name,anchors in required.items():
        for anchor in anchors:
            if texts[name].count(anchor)!=(2 if name=='test_internal/pin/tb_pin.v' and anchor=='.carrier_active(carrier_active)' else 1):
                raise ValueError('Review changed pin identity anchor: '+name+' '+anchor)
    if texts['src/trw_pin_tx.v'].count('carrier_active_q<=')!=2:
        raise ValueError('Changed carrier state writer inventory')
    # h_d is unsigned12 bits, so subtraction lies in [0x1f000,0x1ffff].
    if any(((0x1ffff-d)>>12)!=0x1f for d in range(4096)):
        raise ValueError('Invalid cursor subtract high-bit identity')
    return dict(original_boolean_rules=original,unsigned_delay_bits=12,
                subtraction_min=0x1f000,subtraction_max=0x1ffff,
                constant_high_bits=list(range(12,17)),carrier_fixture='FULL=0 cached carrier input=0, reset-or-update writes0')


def classify(group, meta):
    match=re.fullmatch(r'(\w+)(?:\[(\d+)\])?:(0->1|1->0)',meta['o'])
    if not match: return None
    signal,index,direction=match[1],int(match[2] or 0),match[3]
    identity=(meta['f'],meta.get('h'),meta.get('page'))
    tx=lean.SCOPES['tx'] if group=='pin-lean' else ('src/trw_pin_tx.v','tb_pin.u_unit.u_tx','v_toggle/trw_pin_tx__F1_U1')
    if identity==tx:
        if signal=='q_sub_m1' and 12<=index<=16 and direction=='1->0': return 'unsigned_subtract_constant_one'
        if group=='pin-lean' and signal=='carrier_active_q' and index==0: return 'masked_carrier_state_after_reset'
    if group!='pin-lean': return None
    if identity==full.SCOPES['rx'] and signal=='rx_tag' and index==0: return 'ordinary_rx_tag_zero_bit'
    if identity==lean.SCOPES['unit']:
        if signal in {'tag_h','rx_tag'} and index==0: return 'ordinary_or_no_bitsync_tag_zero_bit'
        if signal in {'od_drives_high','load_not_free'} and index==0: return 'boolean_diagnostic'
    return None


def main(baseline,directed,candidate,state_proof,output):
    baseline,directed,candidate,state_proof,output=map(Path,[baseline,directed,candidate,state_proof,output])
    output.unlink(missing_ok=True)
    reviewed=rules(candidate)
    rerun=ROOT/'build/pin-identity-parent-review.json'
    # Recheck all recorded sources, tool identities, native counters, raw
    # artifacts, testcase XML, emitted witnesses and disabled-state proof.
    review_directed(baseline,directed,candidate,rerun,['pin-full','pin-lean'],state_proof)
    parent=json.loads(rerun.read_text())
    parent_path=ROOT/'docs/reports/phase4_fixed_directed_review_48939293933.json'
    accepted=json.loads(parent_path.read_text())
    for group in ['pin-full','pin-lean']:
        if parent['evidence'][group]!=accepted['evidence'][group] or parent['runs'][group]!=accepted['runs'][group]:
            raise ValueError('Parent evidence does not reproduce: '+group)
    remote=Path('/home/runner/work/protocol-emulator-asic/protocol-emulator-asic/candidate')
    results={}
    for group,module in [('pin-full',full),('pin-lean',lean)]:
        previous=module.ROOT
        try:
            module.ROOT=candidate;old_rules=module.rules()
        finally:
            module.ROOT=previous
        old=counters((baseline/(group+'.dat')).read_text(),remote)
        new=counters((directed/('phase4-fixed-directed-'+group)/'coverage.dat').read_text(),remote)
        compare(old,new);additional=[];classes=Counter();remaining=0
        for key,hit in old.items():
            meta=dict(key);reason=classify(group,meta)
            if reason and (hit or new[key]):
                raise ValueError('Observed counter contradicts pin identity: '+str(meta))
            if hit or new[key]:continue
            prior=module.classify(meta,old_rules)
            if prior!='unresolved' or (group=='pin-lean' and state.classify(meta)):continue
            if reason:
                classes[reason]+=1;additional.append(dict(native_identity=meta,reason=reason))
            else:remaining+=1
        before=accepted['runs'][group]['remaining_unresolved']
        if before!=remaining+len(additional): raise ValueError('Pin addendum inventory does not reconcile')
        results[group]=dict(previous_unresolved=before,additional_explained=len(additional),
            remaining_unresolved=remaining,classifications=dict(classes),native_points=additional,
            baseline_zero_directions=accepted['runs'][group]['baseline_zero_directions'])
    sources=['src/trw_pin_tx.v','src/trw_pin_rx.v','src/trw_pin_bs.v','src/trw_pin_unit.v',
             'src/trw_pin_cfg.v','src/trw_defs.vh','test_internal/pin/tb_pin.v']
    helpers=['phase4_pin_identity_addendum.py','phase4_fixed_directed_review.py',
             'phase4_lean_constant_review.py','phase4_full_pin_constant_review.py',
             'phase4_lean_state_review.py','phase4_host_coverage_delta.py','phase4_coverage.py']
    output.write_text(json.dumps(dict(ci_runs=['48892549945','48939293933'],
        parent_receipt_sha256=sha(parent_path),reproduced_parent_review_sha256=sha(rerun),
        parent_evidence={g:parent['evidence'][g] for g in results},
        source_sha256={n:sha(candidate/n) for n in sources},
        reviewer_sha256={'scripts/ci/'+n:sha(ROOT/'scripts/ci'/n) for n in helpers},
        rules=reviewed,groups=results,phase4_gate_complete=False,
        scope='Additional exact component Boolean/encoding/unsigned-width identities and FULL0 cached-carrier reset/update history only. Source explanations are not new exercised coverage. Native denominators/counters remain intact. No chip wildcard/per-instance or full coverage closure claim.'),indent=2)+'\n')
    print({g:{k:v for k,v in r.items() if k!='native_points'} for g,r in results.items()})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['baseline','directed','candidate','state-proof','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();main(a.baseline,a.directed,a.candidate,a.state_proof,a.output)
