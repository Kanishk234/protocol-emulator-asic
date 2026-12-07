"""Bind the isolated BITSYNC fix to exact failing controls and candidate runs."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from phase4_coverage import ROOT,sha,validate_xml,case_inventory,BLOCKS
from phase4_capture_retry_review import checked_cases


def check_negative(path,expected):
    cases=checked_cases(path)
    if set(cases)!=expected:raise ValueError('Incomplete old-source boundary matrix')
    for key,case in cases.items():
        if any(case.find(tag) is not None for tag in ['error','skipped']):raise ValueError('Old control has error/skip')
        failed=case.find('failure') is not None
        if failed!=('/stuff=15/' in '/'+key[1]+'/'):raise ValueError('Wrong old-source failing case')


def validate_resolution(record):
    safety=record['proofs']['safety'];cover=record['proofs']['reachable']
    if safety['status']!='PASS' or safety['engine']!='abc pdr':raise ValueError('Missing unbounded flag safety')
    if cover['status']!='PASS' or len(cover['witnesses_sha256'])!=2 or len(cover['cover_steps'])!=2:
        raise ValueError('Missing native flag/abort covers')
    if set(record['mutation_controls'])!={'original_due','bad_word_reset'}:raise ValueError('Incomplete semantic controls')
    for row in record['mutation_controls'].values():
        if row['status']!='FAIL' or not row['witnesses_sha256']:raise ValueError('Missing actual flag fault witness')


def main():
    folder=ROOT/'build/bs-flag-candidate';output=ROOT/'build/phase4-bs-flag-candidate-review.json';output.unlink(missing_ok=True)
    old=(ROOT/'src/trw_pin_bs.v').read_text();new=(folder/'src/trw_pin_bs.v').read_text()
    a="wire        s_due    = (stuff_n != 4'd0) && (rc == stuff_n) && lvl_ok && (stuff_on || post);"
    b="wire        s_due    = !f6 && (stuff_n != 4'd0) && (rc == stuff_n) && lvl_ok && (stuff_on || post);"
    if old.count(a)!=1 or new!=old.replace(a,b):raise ValueError('Candidate differs from the reviewed expression')
    inputs={str(p.relative_to(ROOT)):sha(p) for p in (folder/'src').glob('*.v*')}
    for p in (folder/'src').glob('*.v*'):
        if p.name!='trw_pin_bs.v' and p.read_bytes()!=(ROOT/'src'/p.name).read_bytes():raise ValueError('Another candidate source changed')
    boundary=case_inventory(ROOT/'test_internal/pin',['test_pin_bs_flag_boundary'])
    expected=case_inventory(ROOT/'test_internal/pin',BLOCKS['pin-full'][1]+['test_pin_bs_queue_boundaries','test_pin_bs_flag_boundary'])
    expected|={('test_pin_event_phase_reset','test_event_sample_restarts_two_phase_position')}|{('test_pin_event_phase_reset',f'test_reset_sample_starts_full_first_phase/order={order}/lengths={length}/event_edge={event}/sample_edge={sample}') for order in [0,1] for length in range(4) for event in ['rise','fall'] for sample in ['rise','fall']}
    if len(expected)!=117 or len(boundary)!=6:raise ValueError('Review changed case inventories')
    artifacts={}
    for simulator in ['icarus','verilator']:
        negative=ROOT/'build/phase4-fixed-coverage'/f'bs-flag-current-{simulator}.xml';check_negative(negative,boundary)
        xml=folder/('icarus-full.xml' if simulator=='icarus' else 'verilator.xml');validate_xml(xml,expected)
        for path in [negative,negative.with_suffix('.log'),xml,xml.with_suffix('.log')]:artifacts[str(path.relative_to(ROOT))]=sha(path)
    unit_path=folder/'formal-unit/result.json';unit=json.loads(unit_path.read_text())
    if unit.get('all_pass') is not True or set(unit['proofs'])!={'qualified','qualified_cover','lean_qualified','lean_qualified_cover'}:
        raise ValueError('Incomplete native unit proof')
    for name,digest in unit['source_sha256'].items():
        path=folder/'src'/Path(name).name if name.startswith('src/') else ROOT/name
        if sha(path)!=digest:raise ValueError('Changed unit proof dependency: '+name)
    for name,row in unit['proofs'].items():
        if row['status']!='PASS':raise ValueError('Native unit proof failed')
        log=folder/'formal-unit'/(name+'.log')
        if sha(log)!=row['log_sha256']:raise ValueError('Changed native unit proof log')
        for witness,digest in row['witnesses_sha256'].items():
            if sha(folder/'formal-unit'/name/witness)!=digest:raise ValueError('Changed unit witness')
    artifacts[str(unit_path.relative_to(ROOT))]=sha(unit_path)
    flag_root=folder/'formal-resolution';flag_path=flag_root/'result.json';flag=json.loads(flag_path.read_text())
    validate_resolution(flag)
    for name,digest in flag['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed dedicated flag proof input')
    for group in ['proofs','mutation_controls']:
        for name,row in flag[group].items():
            if sha(flag_root/(name+'.log'))!=row['log_sha256']:raise ValueError('Changed dedicated flag proof log')
            for witness,digest in row['witnesses_sha256'].items():
                if sha(flag_root/name/witness)!=digest:raise ValueError('Changed flag witness')
    artifacts[str(flag_path.relative_to(ROOT))]=sha(flag_path)
    for path in [folder/'verilator/Vtop',folder/'verilator/Vtop__verFiles.dat',folder/'icarus/sim.vvp',folder/'icarus/cmds.f']:
        artifacts[str(path.relative_to(ROOT))]=sha(path)
    tool_inputs={str(p.relative_to(ROOT)):sha(p) for p in [ROOT/'scripts/ci/phase4_bs_flag_candidate_review.py',ROOT/'test_internal/pin/test_pin_bs_flag_boundary.py',ROOT/'test_internal/pin/test_pin_bs_queue_boundaries.py',ROOT/'test_internal/pin/test_pin_event_phase_reset.py',ROOT/'test_internal/pin/pinlib.py',ROOT/'test_internal/pin/Makefile',ROOT/'test_internal/pin/tb_pin.v']}
    result=dict(candidate_inputs_sha256=inputs,test_review_inputs_sha256=tool_inputs,artifact_sha256=artifacts,
        current_source_negative_cases_per_simulator=dict(passed=4,failed_as_expected=2),candidate_cases_per_simulator=117,
        candidate_native_unit_proofs_pass=True,dedicated_flag_proof_and_controls_pass=True,adopted=False,physical_qualification=False,phase4_gate_complete=False,
        scope='Isolated one-expression BITSYNC flag candidate. Both simulators reproduce only the two maximum-run failures on old source and pass all117 candidate cases. Existing full/lean native unit flag/queue safety and covers pass under their original static interface premises. Dedicated unbounded flag/abort safety, both covers and actual old-expression/bad-reset controls pass. Physical qualification remains separate; no accepted main or phase claim.')
    output.write_text(json.dumps(result,indent=2)+'\n');print('Old boundary controls and both117-case candidate runs verified; native unit tasks pass.')


if __name__=='__main__':main()
