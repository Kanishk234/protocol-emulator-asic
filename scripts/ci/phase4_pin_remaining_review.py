"""Independently accept incremental native pin cases and exact coverage deltas."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from phase4_coverage import ROOT,sha,validate_xml
from phase4_host_coverage_delta import counters,compare
from phase4_pin_identity_addendum import main as identity_review,classify as extra_identity
import phase4_lean_constant_review as lean
import phase4_full_pin_constant_review as full
import phase4_lean_state_review as state
from verify_integrated_candidate import verify

EXPECTED={('test_pin_remaining_paths','test_odd_fraction_shift_words/order='+str(n)) for n in [0,1]}|{('test_pin_remaining_paths','test_linked_and_manual_sample_collision')}


def git_sha(revision,name):
    if Path(name).is_absolute() or '..' in Path(name).parts:raise ValueError('Unsafe historical input')
    return hashlib.sha256(subprocess.check_output(['git','show',revision+':'+name],cwd=ROOT)).hexdigest()


def main(artifacts,baseline,directed,candidate,state_proof,output):
    artifacts,baseline,directed,candidate,state_proof,output=map(Path,[artifacts,baseline,directed,candidate,state_proof,output])
    output.unlink(missing_ok=True)
    base=json.loads((baseline/'combined-report.json').read_text())
    base_campaign=json.loads((baseline/'campaign.json').read_text())
    qualification=verify(ROOT)
    parent_path=ROOT/'docs/reports/phase4_pin_identity_addendum_48892549945.json'
    parent=json.loads(parent_path.read_text())
    reproduced=ROOT/'build/pin-remaining-parent-review.json'
    identity_review(baseline,directed,candidate,state_proof,reproduced)
    if json.loads(reproduced.read_text())!=parent:raise ValueError('Pin identity parent does not reproduce exactly')
    evidence={};native={};run=None
    for simulator in ['icarus','verilator']:
        for mode in [0,1]:
            folder=artifacts/f'pin-remaining-{simulator}-full{mode}'
            data=json.loads((folder/'campaign.json').read_text());inputs=json.loads((folder/'inputs.json').read_text())
            if run is None:run=data['ci_run']
            if (data['ci_run']!=run or not str(run).isdecimal() or data['full']!=mode or data['simulator']!=simulator
                    or data['candidate_revision']!='7c75db9e36ae4ebc82633bd25b990f7ed64a2b21'
                    or data['input_sha256']!=base['source_sha256'] or data['qualification']!=qualification):
                raise ValueError('Mismatched native pin campaign inputs')
            if any(inputs[k]!=data[k] for k in inputs):raise ValueError('Campaign and input receipt disagree')
            if data['tests']!=3 or data['failures'] or data['skips'] or validate_xml(folder/'results.xml',EXPECTED)!=3:
                raise ValueError('Incomplete native pin case inventory')
            if {tuple(c) for c in data['expected_tests']}!=EXPECTED:raise ValueError('Wrong reported case inventory')
            revision=data['orchestration_revision'];overlay=data['overlay']
            if overlay['source_revision']!=revision or overlay['path']!='test_internal/pin/test_pin_remaining_paths.py':
                raise ValueError('Wrong explicit test overlay')
            if git_sha(revision,overlay['path'])!=overlay['sha256'] or git_sha(revision,'scripts/ci/phase4_pin_remaining_campaign.py')!=data['runner_sha256']:
                raise ValueError('Overlay or orchestration Git binding differs')
            for name,digest in data['artifact_sha256'].items():
                if Path(name).name!=name or sha(folder/name)!=digest:raise ValueError('Changed native artifact: '+name)
            witnesses=list(folder.glob('witness-*.json'))
            if {p.name for p in witnesses}!={'witness-shift0.json','witness-shift1.json','witness-collision.json'}:
                raise ValueError('Incomplete native functional witnesses')
            for p in witnesses:
                w=json.loads(p.read_text())
                if w['full']!=bool(mode):raise ValueError('Wrong witness FULL setting')
                expected_sources={'test_internal/pin/test_pin_remaining_paths.py','test_internal/pin/pinlib.py',
                    'test_internal/pin/tb_pin.v','test_internal/pin/Makefile','scripts/ci/promoted_rtl.vlt',
                    'spec/tripwire.yaml','tools/tripwire_spec.py'}|{'src/'+n for n in
                    ['trw_pin_cfg.v','trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v',
                     'trw_pin_unit.v','trw_defs.vh','trw_assert.vh']}
                if set(w['source_sha256'])!=expected_sources:raise ValueError('Incomplete native witness source inventory')
                for name,digest in w['source_sha256'].items():
                    expected=overlay['sha256'] if name==overlay['path'] else base['source_sha256'].get(name)
                    if digest!=expected:raise ValueError('Wrong witness source: '+name)
                if 'shift' in p.name:
                    if w['words']!=[65535,65535,0,0x2d3b,0]*5 or w['period_q8']!=1281 or w['word_bits']!=15 or w['order']!=int(p.stem[-1]):
                        raise ValueError('Wrong full-carry waveform witness')
                elif w['publications']!=[[22,0,1]] or w['sample_clock']!=22 or w['clear_observed_clock']!=41:
                    raise ValueError('Wrong coincident-sample witness')
            if simulator=='verilator':
                if data['simulator_version']!=base_campaign['verilator_version']:raise ValueError('Native counter tool version differs')
                native[mode]=folder/'coverage.dat'
            evidence[f'{simulator}-full{mode}']=dict(receipt_sha256=sha(folder/'campaign.json'),
                artifact_sha256=data['artifact_sha256'],source_revision=revision,overlay=overlay,tests=3)
    remote=Path('/home/runner/work/protocol-emulator-asic/protocol-emulator-asic/candidate')
    results={}
    for mode,module in [(0,lean),(1,full)]:
        group='pin-lean' if mode==0 else 'pin-full'
        old=counters((baseline/(group+'.dat')).read_text(),remote)
        earlier=counters((directed/('phase4-fixed-directed-'+group)/'coverage.dat').read_text(),remote)
        now=counters(native[mode].read_text(),remote);compare(old,now);compare(old,earlier)
        previous=module.ROOT
        try:module.ROOT=candidate;rules=module.rules()
        finally:module.ROOT=previous
        newly=[];remaining=[]
        for key,hit in old.items():
            meta=dict(key)
            prior=module.classify(meta,rules)!='unresolved' or bool(mode==0 and state.classify(meta)) or bool(extra_identity(group,meta))
            if prior and (hit or earlier[key] or now[key]):
                # Existing full/lean classifiers also describe constants whose
                # one startup direction may be exercised. Refuse conflicts on
                # the original zero points being explained, never on old hits.
                if not hit and not earlier[key]:raise ValueError('New hit contradicts accepted source/proof explanation: '+str(meta))
            if hit or earlier[key] or prior:continue
            (newly if now[key] else remaining).append(meta)
        before=parent['groups'][group]['remaining_unresolved']
        if before!=len(newly)+len(remaining):raise ValueError('Incremental zero inventory does not reconcile')
        results[group]=dict(previous_unresolved=before,newly_exercised=len(newly),remaining_unresolved=len(remaining),
            baseline_zero_directions=parent['groups'][group]['baseline_zero_directions'],
            newly_exercised_native_points=newly,remaining_native_points=remaining)
    output.write_text(json.dumps(dict(ci_run=run,parent_receipt_sha256=sha(parent_path),
        reproduced_parent_sha256=sha(reproduced),evidence=evidence,groups=results,
        reviewer_sha256=sha(Path(__file__)),phase4_gate_complete=False,
        scope='Twelve passing native cases with explicit new stimulus overlay on unchanged qualified hardware. Only identical native baseline-zero points newly exercised are credited. Raw counters/denominators unchanged; no chip/wildcard per-instance transfer or whole coverage gate claim.'),indent=2)+'\n')
    print({g:{k:v for k,v in d.items() if not k.endswith('native_points')} for g,d in results.items()})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['artifacts','baseline','directed','candidate','state-proof','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();main(a.artifacts,a.baseline,a.directed,a.candidate,a.state_proof,a.output)
