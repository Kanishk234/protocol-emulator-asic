"""Accept exact native BITSYNC witnesses and incremental full-pin counters."""
import argparse
import json
from pathlib import Path
from phase4_coverage import ROOT,sha,validate_xml
from phase4_host_coverage_delta import counters,compare
from phase4_pin_pending_review import git_sha
from phase4_pin_bound_review import main as parent_review
from verify_integrated_candidate import verify
import tripwire_spec as S

MODULE='test_pin_bs_remaining'
OVERLAY='test_internal/pin/'+MODULE+'.py'
CASES=['test_long_readback_status_counts','test_blocked_status_preserves_first_and_drops_later',
    'test_response_jam_sixteen_bits_after_four_samples','test_armed_jam_sixteen_high_bits_after_stuff_error',
    'test_sixteen_se0_bits_then_one_j_bit']
WITNESSES={'long-status','blocked-status','response-jam','armed-jam','wide-se0'}


def delta(old,new,previous,remaining):
    compare(old,new)
    for earlier in previous:compare(old,earlier)
    unresolved={tuple(sorted(meta.items())) for meta in remaining}
    if len(unresolved)!=len(remaining) or any(key not in old or old[key] for key in unresolved):
        raise ValueError('Invalid original unresolved inventory')
    newly=[];still=[]
    for key,hit in old.items():
        prior=hit or any(earlier[key] for earlier in previous)
        if key in unresolved:
            if prior:raise ValueError('Unresolved point was already exercised')
            (newly if new[key] else still).append(dict(key))
        elif not prior and new[key]:raise ValueError('New hit contradicts accepted source/proof explanation')
    return newly,still


def witness(name,row):
    publications=row['publications'];takes=row['takes']
    if name=='long-status':
        events=[(tag,value) for _,tag,value in publications if tag!=0]
        data=[value for _,tag,value in publications if tag==0]
        if (events!=[(2,0xa000|(i<<1)) for i in range(1040)] or data[:1040]!=[0]*1040
                or len(data)<1040 or row['bit_count']!=1040 or len(takes)!=66
                or takes[0]!=[10,1,(S.PIN_CMD['LINE']<<12)|2] or any(t[1:]!=[0,65535] for t in takes[1:])):
            raise ValueError('Wrong long native readback witness')
    elif name=='blocked-status':
        events=[(n,value) for n,tag,value in publications if tag==2]
        expected=list(range(8))+list(range(50,64))
        if ([v for _,v in events]!=[0xa000|(i<<1) for i in expected]
                or next(((n,v) for n,v in events if n>=700),None)!=(701,0xa00e)
                or any(365<=n<=700 for n,_,_ in publications) or row['blocked_clocks']!=[360,700]
                or row['retained_status']!=0xa00e):raise ValueError('Wrong blocked native status witness')
    elif name=='response-jam':
        if (takes!=[[310,1,0xbfe0]] or row['drive_interval']!=[343,471]
                or row['length_bits']!=16 or row['delay_samples']!=4
                or any(tag!=0 or value!=0 for _,tag,value in publications)):
            raise ValueError('Wrong response JAM witness')
    elif name=='armed-jam':
        if (takes!=[[290,1,0xbf30]] or publications!=[[348,3,0x1005]]
                or row['drive_interval']!=[351,479] or row['length_bits']!=16
                or row['stuff_error_line_bit']!=5):raise ValueError('Wrong armed JAM witness')
    elif name=='wide-se0':
        interval=row['drive_interval']
        if (takes!=[[20,1,(S.PIN_CMD['LINE']<<12)|0xf10]] or publications or row['se0_bits']!=16 or row['j_bits']!=1
                or interval[1]-interval[0]!=136):raise ValueError('Wrong SE0/J witness')
    else:raise ValueError('Unknown native BITSYNC witness')


def main(artifacts,pending_artifacts,previous_artifacts,baseline,directed,candidate,state_proof,rx_artifacts,output):
    artifacts,pending_artifacts,previous_artifacts,baseline,directed,candidate,state_proof,rx_artifacts,output=map(Path,
        [artifacts,pending_artifacts,previous_artifacts,baseline,directed,candidate,state_proof,rx_artifacts,output])
    output.unlink(missing_ok=True)
    parent_path=ROOT/'docs/reports/phase4_pin_bound_review_49041973647.json';parent=json.loads(parent_path.read_text())
    reproduced=ROOT/'build/bs-remaining-parent-review.json'
    parent_review(pending_artifacts,previous_artifacts,baseline,directed,candidate,state_proof,rx_artifacts,reproduced)
    if json.loads(reproduced.read_text())!=parent:raise ValueError('Accepted native pin parent does not reproduce')
    base=json.loads((baseline/'combined-report.json').read_text());base_campaign=json.loads((baseline/'campaign.json').read_text())
    qualification=verify(ROOT);evidence={};run=None;native=None
    for simulator in ['icarus','verilator']:
        folder=artifacts/f'bs-remaining-{simulator}-full1'
        row=json.loads((folder/'campaign.json').read_text());inputs=json.loads((folder/'inputs.json').read_text())
        if run is None:run=row['ci_run']
        if (row['ci_run']!=run or not str(run).isdecimal() or row['full']!=1 or row['simulator']!=simulator
                or row['candidate_revision']!='7c75db9e36ae4ebc82633bd25b990f7ed64a2b21'
                or row['input_sha256']!=base['source_sha256'] or row['qualification']!=qualification
                or any(row.get(k)!=v for k,v in inputs.items())):raise ValueError('Different native BITSYNC campaign inputs')
        expected={(MODULE,name) for name in CASES}
        if (row['tests']!=5 or row['failures'] or row['skips'] or validate_xml(folder/'results.xml',expected)!=5
                or {tuple(c) for c in row['expected_tests']}!=expected):raise ValueError('Incomplete native BITSYNC cases')
        revision=row['orchestration_revision'];overlay=row['overlay']
        if (overlay['path']!=OVERLAY or overlay['source_revision']!=revision
                or git_sha(revision,OVERLAY)!=overlay['sha256']
                or git_sha(revision,'scripts/ci/phase4_bs_remaining_campaign.py')!=row['runner_sha256']):
            raise ValueError('Wrong BITSYNC overlay/orchestration Git binding')
        actual_files={p.name for p in folder.iterdir() if p.is_file() and p.name!='campaign.json'}
        if actual_files!=set(row['artifact_sha256']):raise ValueError('Different retained BITSYNC artifact inventory')
        for name,digest in row['artifact_sha256'].items():
            if Path(name).name!=name or sha(folder/name)!=digest:raise ValueError('Changed BITSYNC artifact: '+name)
        paths=list(folder.glob('witness-*.json'))
        if {p.name for p in paths}!={'witness-'+n+'.json' for n in WITNESSES}:raise ValueError('Incomplete BITSYNC witnesses')
        for path in paths:
            w=json.loads(path.read_text());sources=w['source_sha256']
            expected_sources={OVERLAY,'test_internal/pin/pinlib.py','test_internal/pin/tb_pin.v','test_internal/pin/Makefile',
                'scripts/ci/promoted_rtl.vlt','spec/tripwire.yaml','tools/tripwire_spec.py'}|{'src/'+n for n in
                ['trw_pin_cfg.v','trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v','trw_pin_unit.v','trw_defs.vh','trw_assert.vh']}
            if set(sources)!=expected_sources or w['full'] is not True:raise ValueError('Different BITSYNC witness input inventory')
            if any(digest!=(overlay['sha256'] if n==OVERLAY else base['source_sha256'].get(n)) for n,digest in sources.items()):
                raise ValueError('Changed BITSYNC witness native/test input')
            witness(path.stem.removeprefix('witness-'),w)
        if simulator=='verilator':
            if row['simulator_version']!=base_campaign['verilator_version']:raise ValueError('Different native counter tool version')
            native=folder/'coverage.dat'
        evidence[simulator]=dict(receipt_sha256=sha(folder/'campaign.json'),artifact_sha256=row['artifact_sha256'],
            source_revision=revision,overlay=overlay,tests=5)
    remote=Path('/home/runner/work/protocol-emulator-asic/protocol-emulator-asic/candidate')
    old=counters((baseline/'pin-full.dat').read_text(),remote);now=counters(native.read_text(),remote)
    earlier=[counters(p.read_text(),remote) for p in [directed/'phase4-fixed-directed-pin-full/coverage.dat',
        previous_artifacts/'pin-remaining-verilator-full1/coverage.dat',pending_artifacts/'pin-pending-verilator-full1/coverage.dat']]
    previous=parent['groups']['pin-full'];newly,remaining=delta(old,now,earlier,previous['remaining_native_points'])
    output.write_text(json.dumps(dict(ci_run=run,parent_receipt_sha256=sha(parent_path),reproduced_parent_sha256=sha(reproduced),
        evidence=evidence,previous_unresolved=previous['remaining_unresolved'],newly_exercised=len(newly),remaining_unresolved=len(remaining),
        baseline_zero_directions=previous['baseline_zero_directions'],newly_exercised_native_points=newly,
        remaining_native_points=remaining,reviewer_sha256=sha(Path(__file__)),phase4_gate_complete=False,
        scope='Five exact new full-pin cases pass both RTL simulators with explicit source overlay and independently checked functional witnesses. Credit only previously unresolved identical native baseline-zero directions. Reject hits contradicting accepted source/proof explanations. Original counters/denominators preserved; no chip/per-instance traffic transfer or coverage gate closure.'),indent=2)+'\n')
    print('Full pin:',previous['remaining_unresolved'],'->',len(remaining),'unresolved;',len(newly),'newly exercised')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['artifacts','pending-artifacts','previous-artifacts','baseline','directed','candidate','state-proof','rx-artifacts','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();main(a.artifacts,a.pending_artifacts,a.previous_artifacts,a.baseline,a.directed,a.candidate,a.state_proof,a.rx_artifacts,a.output)
