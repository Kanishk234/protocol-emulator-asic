"""Map accepted native BITSYNC state bounds to exact full-pin zero directions."""
import argparse
import json
from pathlib import Path
import re
from phase4_coverage import ROOT,sha
from phase4_bs_remaining_review import main as parent_review
from phase4_bs_retained_accept import main as proof_review
from phase4_full_pin_constant_review import SCOPES


def classify(meta):
    if (meta['f'],meta.get('h'),meta.get('page'))!=SCOPES['bs']:return None
    signal=meta['o'].rsplit(':',1)[0]
    if meta['o'].rsplit(':',1)[-1] not in ['0->1','1->0']:return None
    if signal in ['w[15]','wn[4]']:return 'proved_retained_bitsync_word_bound'
    if signal=='q_clash':return 'proved_native_queue_load_dequeue_exclusion'
    return None


def anchors(candidate,proof):
    names=['src/trw_pin_bs.v','src/trw_pin_cfg.v','src/trw_pin_unit.v','src/trw_defs.vh',
        'src/trw_assert.vh','test_internal/pin/tb_pin.v']
    def compact(path):
        text=re.sub(r'/\*.*?\*/|//[^\n]*','',path.read_text(),flags=re.S)
        return re.sub(r'\s+','',text)
    texts={n:compact(candidate/n) for n in names}
    unit=texts['src/trw_pin_unit.v'];start=unit.index('trw_pin_bs#(')
    texts['src/trw_pin_unit.v']=unit[start:unit.index(');',start)+2]
    for n in ['src/trw_pin_bs.v','src/trw_defs.vh','src/trw_assert.vh']:
        if sha(candidate/n)!=proof['source_sha256'][n]:raise ValueError('Different proved native source: '+n)
    required={
        'src/trw_pin_bs.v':["if(!rst_n||restart||!active)begin",'w<=16\'d0;wn<=5\'d0;wlen_o<=5\'d0;',
            'if(tx_take&&c_rxs)beginw<=16\'d0;wn<=5\'d0;end'],
        'src/trw_pin_cfg.v':['restart<=we&&(waddr<NW);',
            "wire[24:0]sample_delta_value={1'b0,cfg[`TRW_PC_SAMPLEOFS_MSB:`TRW_PC_SAMPLEOFS_LSB]}-{1'b0,cfg[`TRW_PC_PERIOD_MSB:`TRW_PC_PERIOD_LSB]};"],
        'src/trw_pin_unit.v':['trw_pin_bs#(.USE_SAMPLE_DELTA(USE_SAMPLE_DELTA),.USE_LEVEL_CACHE(USE_LEVEL_CACHE))u_bs(',
            '.idle(idle),.idle_next(idle_next)', '.sampleofs(sampleofs),.sample_delta(sample_delta)'],
        'test_internal/pin/tb_pin.v':['.USE_LEVEL_CACHE(1),.USE_BITSYNC_ACTIVE(1),.USE_SAMPLE_DELTA(1)',
            '? (rst_n&&wdata[`TRW_PC_IDLE_LSB]):cfg[`TRW_PC_IDLE_LSB];'.replace(' ', '')]}
    for n,values in required.items():
        if any(texts[n].count(v)!=1 for v in values):raise ValueError('Changed native config/reset/cache mapping: '+n)
    return {n:sha(candidate/n) for n in names}


def main(a):
    output=Path(a.output);output.unlink(missing_ok=True)
    parent_path=ROOT/'docs/reports/phase4_bs_remaining_review_49066381695.json'
    reproduced=ROOT/'build/bs-bound-parent-review.json'
    parent_review(a.artifacts,a.pending_artifacts,a.previous_artifacts,a.baseline,a.directed,a.candidate,a.state_proof,a.rx_artifacts,reproduced)
    parent=json.loads(parent_path.read_text())
    if json.loads(reproduced.read_text())!=parent:raise ValueError('New exercised BITSYNC parent does not reproduce')
    checked=ROOT/'build/bs-bound-proof-review.json';proof_review(a.bs_artifacts,checked)
    accepted=ROOT/'docs/reports/phase4_bs_retained_acceptance_49071933968.json';proof=json.loads(accepted.read_text())
    if json.loads(checked.read_text())!=proof:raise ValueError('Native retained-state acceptance does not reproduce')
    sources=anchors(Path(a.candidate),proof);explained=[];remaining=[]
    for meta in parent['remaining_native_points']:
        reason=classify(meta)
        if reason:explained.append(dict(native_identity=meta,reason=reason))
        else:remaining.append(meta)
    if len(explained)+len(remaining)!=parent['remaining_unresolved']:raise ValueError('Native remaining inventory does not reconcile')
    if len(explained)!=6:raise ValueError('Different six-point native bound mapping')
    output.write_text(json.dumps(dict(parent_receipt_sha256=sha(parent_path),reproduced_parent_sha256=sha(reproduced),
        proof_acceptance_sha256=sha(accepted),source_sha256=sources,previous_unresolved=parent['remaining_unresolved'],
        additional_explained=len(explained),remaining_unresolved=len(remaining),newly_exercised=0,
        baseline_zero_directions=parent['baseline_zero_directions'],explained_native_points=explained,
        remaining_native_points=remaining,reviewer_sha256=sha(Path(__file__)),phase4_gate_complete=False,
        scope='Exact full-pin component mapping of independently accepted static-configuration native BITSYNC word/count bounds and queue exclusion. Config writes assert restart and framing resets before next static epoch; coherent native cached configuration. Six source/proof explanations, zero new hits. Emitted w1/wn1 remain dynamic. No chip/per-instance transfer or coverage/L5b gate closure.'),indent=2)+'\n')
    print('Full pin:',parent['remaining_unresolved'],'->',len(remaining),';',len(explained),'new proof explanations;0 new hits')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['artifacts','pending-artifacts','previous-artifacts','baseline','directed','candidate','state-proof','rx-artifacts','bs-artifacts','output']:p.add_argument('--'+name,type=Path,required=True)
    main(p.parse_args())
