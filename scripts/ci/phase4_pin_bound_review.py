"""Derive exact zero-extension and lean PULSE-state toggle explanations."""
import argparse
import json
from pathlib import Path
import re
from phase4_coverage import ROOT,sha
from phase4_pin_pending_review import main as parent_review
from phase4_rx_framing_accept import main as framing_review
from phase4_lean_state_review import validate_proof
import phase4_lean_constant_review as lean
import phase4_full_pin_constant_review as full


def anchors(candidate):
    bs=re.sub(r'\s+','',(candidate/'src/trw_pin_bs.v').read_text())
    for name,source in [('per','period'),('sof','sampleofs'),('sj','sjw')]:
        anchor="wire[24:0]"+name+"={1'b0,"+source+"};"
        if bs.count(anchor)!=1:raise ValueError('Changed zero-extension expression: '+name)
    tx=re.sub(r'\s+','',(candidate/'src/trw_pin_tx.v').read_text())
    if tx.count("wirepl_zero=(pt==12'd0)&&(ps==8'd0);")!=1:
        raise ValueError('Changed PULSE zero-state expression')
    proof=json.loads((ROOT/'docs/reports/phase4_lean_disabled_state.json').read_text())
    validate_proof(proof)
    for name in ['src/trw_pin_tx.v','src/trw_defs.vh']:
        if sha(candidate/name)!=proof['source_sha256'][name]:raise ValueError('Candidate differs from lean-state proof')
    cfg=re.sub(r'\s+','',(candidate/'src/trw_pin_cfg.v').read_text())
    rx=re.sub(r'\s+','',(candidate/'src/trw_pin_rx.v').read_text())
    unit=re.sub(r'\s+','',(candidate/'src/trw_pin_unit.v').read_text())
    fixture=re.sub(r'\s+','',(candidate/'test_internal/pin/tb_pin.v').read_text())
    required=[(cfg,'restart<=we&&(waddr<NW);'),
        (rx,"if(!rst_n||restart)beginfw<=16'h0000;fc<=5'd0;"),
        (unit,'trw_pin_rx#(.FRAC(FRAC))u_rx('),
        (fixture,'.cfg(cfg),.restart(restart)'),
        (fixture,'.restart(restart),.live(live),.cfg(cfg)')]
    if any(anchor not in text for text,anchor in required):raise ValueError('Changed configuration/reset-to-native-RX wiring')
    framing=json.loads((ROOT/'docs/reports/phase4_rx_framing_acceptance_49042540358.json').read_text())
    for name in ['src/trw_pin_rx.v','src/trw_defs.vh']:
        if sha(candidate/name)!=framing['source_sha256'][name]:raise ValueError('Changed native RX source for coverage mapping')
    return dict(framing_acceptance_sha256=sha(ROOT/'docs/reports/phase4_rx_framing_acceptance_49042540358.json'),
        framing_configuration_epochs='Native config writes assert restart; reset clears retained frame before next static configuration epoch. fc_b/fw_b only select retained state or zero.',
        zero_extended_bits=dict(per=24,sof=24,sj=24),
        lean_zero_inputs=dict(pt=12,ps=8),lean_expression='(pt==0)&&(ps==0)',
        lean_state_proof_sha256=sha(ROOT/'docs/reports/phase4_lean_disabled_state.json'))


def classify(group,meta):
    identity=(meta['f'],meta.get('h'),meta.get('page'))
    if group=='pin-full' and identity==full.SCOPES['bs']:
        if meta['o'] in {n+'[24]:'+d for n in ['per','sof','sj'] for d in ['0->1','1->0']}:
            return 'explicit_zero_extension'
    if group=='pin-lean' and identity==lean.SCOPES['tx'] and meta['o']=='pl_zero:1->0':
        return 'proved_pt_ps_zero_implies_pl_zero_one'
    if identity==full.SCOPES['rx'] and meta['o'] in {n+'['+str(bit)+']:'+d
            for n,bit in [('fw',15),('fc',4),('fw_b',15),('fc_b',4)] for d in ['0->1','1->0']}:
        return 'proved_native_retained_framing_bound'
    return None


def main(artifacts,previous_artifacts,baseline,directed,candidate,state_proof,rx_artifacts,output):
    candidate,output=Path(candidate),Path(output);output.unlink(missing_ok=True)
    parent_path=ROOT/'docs/reports/phase4_pin_pending_review_49041973647.json'
    parent=json.loads(parent_path.read_text());reproduced=ROOT/'build/pin-bound-parent-review.json'
    parent_review(artifacts,previous_artifacts,baseline,directed,candidate,state_proof,reproduced)
    if json.loads(reproduced.read_text())!=parent:raise ValueError('Native pending-path parent does not reproduce')
    checked=ROOT/'build/rx-framing-bound-parent.json'
    framing_review(rx_artifacts,checked)
    if json.loads(checked.read_text())!=json.loads((ROOT/'docs/reports/phase4_rx_framing_acceptance_49042540358.json').read_text()):
        raise ValueError('Native framing acceptance does not reproduce')
    rules=anchors(candidate);groups={}
    for group,row in parent['groups'].items():
        explained=[];remaining=[]
        for meta in row['remaining_native_points']:
            reason=classify(group,meta)
            if reason:explained.append(dict(native_identity=meta,reason=reason))
            else:remaining.append(meta)
        if row['remaining_unresolved']!=len(explained)+len(remaining):raise ValueError('Zero inventory does not reconcile')
        groups[group]=dict(previous_unresolved=row['remaining_unresolved'],additional_explained=len(explained),
            remaining_unresolved=len(remaining),explained_native_points=explained,remaining_native_points=remaining,
            baseline_zero_directions=row['baseline_zero_directions'])
    output.write_text(json.dumps(dict(parent_receipt_sha256=sha(parent_path),reproduced_parent_sha256=sha(reproduced),
        source_sha256={n:sha(candidate/n) for n in ['src/trw_pin_bs.v','src/trw_pin_tx.v','src/trw_pin_rx.v','src/trw_pin_cfg.v','src/trw_pin_unit.v','src/trw_defs.vh','test_internal/pin/tb_pin.v']},
        rules=rules,groups=groups,reviewer_sha256=sha(Path(__file__)),phase4_gate_complete=False,
        scope='Exact component source and accepted reset-qualified native-state derivations. Explanations are not exercised hits. Original counters/denominators unchanged; no chip/per-instance transfer or coverage gate completion.'),indent=2)+'\n')
    print({g:{k:v for k,v in r.items() if not k.endswith('native_points')} for g,r in groups.items()})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['artifacts','previous-artifacts','baseline','directed','candidate','state-proof','rx-artifacts','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();main(a.artifacts,a.previous_artifacts,a.baseline,a.directed,a.candidate,a.state_proof,a.rx_artifacts,a.output)
