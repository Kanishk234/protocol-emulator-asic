"""Rebuild and review the isolated RX event/sample phase-reset candidate."""
import argparse
import ast
import difflib
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
from phase4_coverage import ROOT,sha,validate_xml
from phase4_i2c_read_byte_witness import verify_record

BASE='a002a5cd03fa8f3d3db4476cc77f927f94792013504ee5ae3b427b35ef970a49'
FOLDER=ROOT/'build/phase4-event-phase-reset'
PATCH=ROOT/'docs/reports/patches/rx_event_phase_reset.patch'
MODULES=['test_pin_tx','test_pin_rx','test_pin_full','test_pin_bs','test_pin_bs_frame','test_pin_bs_tx','test_pin_bs_b3','test_pin_event_phase_reset']


def prepare():
    source=ROOT/'src/trw_pin_rx.v'
    if sha(source)!=BASE:raise ValueError('Changed qualified baseline; review before rebuilding candidate')
    old="                fw <= fw_add;\n                fc <= fc_b + 5'd1;\n                ftaint <= taint;\n"
    original=source.read_text()
    if original.count(old)!=1:raise ValueError('Changed sample branch')
    fixed=original.replace(old,old+'                fph <= fph_b;\n')
    patch=''.join(difflib.unified_diff(original.splitlines(keepends=True),fixed.splitlines(keepends=True),fromfile='a/src/trw_pin_rx.v',tofile='b/src/trw_pin_rx.v'))
    if PATCH.read_text()!=patch:raise ValueError('Candidate differs from reviewed one-assignment patch')
    candidate=FOLDER/'candidate-src';candidate.mkdir(parents=True,exist_ok=True)
    for path in (ROOT/'src').glob('*.v*'):shutil.copyfile(path,candidate/path.name)
    (candidate/'trw_pin_rx.v').write_text(fixed)
    print('Isolated candidate prepared; qualified source unchanged')


def expected_cases():
    cases=set()
    for name in MODULES:
        tree=ast.parse((ROOT/'test_internal/pin'/f'{name}.py').read_text())
        for node in tree.body:
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and any(ast.unparse(d).startswith('cocotb.test(') for d in node.decorator_list):cases.add((name,node.name))
    if len(cases)!=61:raise ValueError('Changed native regression case inventory')
    return cases


def review():
    output=FOLDER/'checkpoint.json';output.unlink(missing_ok=True)
    candidate=FOLDER/'candidate-src'
    if sha(ROOT/'src/trw_pin_rx.v')!=BASE:raise ValueError('Changed baseline')
    # Verify deterministic preparation against the already-tested candidate.
    saved=sha(candidate/'trw_pin_rx.v');prepare()
    if sha(candidate/'trw_pin_rx.v')!=saved:raise ValueError('Tested candidate differs from reviewed patch')
    artifacts={};negative={};positive={};single={('test_pin_event_phase_reset','test_event_sample_restarts_two_phase_position')}
    for stem in ['baseline-icarus','baseline-verilator-lean','baseline-verilator-full']:
        path=FOLDER/(stem+'.xml');cases=list(ET.parse(path).getroot().iter('testcase'))
        if len(cases)!=1 or cases[0].find('failure') is None or cases[0].find('error') is not None:raise ValueError('Missing real baseline assertion failure')
        log=FOLDER/(stem+'.log')
        if '[(30, 0, 0), (38, 2, 1)]' not in log.read_text():raise ValueError('Wrong baseline failure symptom')
        negative[stem]='actual missing DATA3 assertion failure'
        for p in [path,log]:artifacts[str(p.relative_to(ROOT))]=sha(p)
    for stem in ['candidate-icarus-0','candidate-icarus-1','candidate-verilator-0','regression-icarus-0','regression-icarus-1','regression-verilator-1']:
        path=FOLDER/(stem+'.xml');validate_xml(path,expected_cases() if stem.startswith('regression') else single)
        positive[stem]=61 if stem.startswith('regression') else 1
        for p in [path,FOLDER/(stem+'.log')]:artifacts[str(p.relative_to(ROOT))]=sha(p)
    proof_path=ROOT/'build/formal_rx_frame_bounds_candidate/result.json';proof=json.loads(proof_path.read_text())
    if proof.get('candidate') is not True:raise ValueError('Wrong proof scope')
    for name,digest in proof['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed candidate proof input')
    for group in ['proofs','mutation_controls']:
        for task,record in proof[group].items():
            verify_record(proof_path.parent/task,record)
            if record['status']!=('PASS' if group=='proofs' else 'FAIL'):raise ValueError('Incomplete candidate property/control')
    if len(proof['proofs']['reachable']['witnesses_sha256'])!=2:raise ValueError('Missing both-order covers')
    names=['src/trw_pin_rx.v',str(PATCH.relative_to(ROOT)),'scripts/ci/phase4_rx_phase_checkpoint.py']+['test_internal/pin/'+name+'.py' for name in MODULES]
    sources={name:sha(ROOT/name) for name in names}
    sources.update({str(p.relative_to(ROOT)):sha(p) for p in candidate.glob('*.v*')})
    output.write_text(json.dumps(dict(source_sha256=sources,artifact_sha256=artifacts,baseline_failures=negative,candidate_passes=positive,candidate_proof_receipt_sha256=sha(proof_path),candidate_proof=proof,
        scope='Isolated one-assignment candidate only. Qualified src/GDS remain unchanged. Native missing-word failures on Icarus and both Verilator parameter sets; positive candidate pin checks/regressions and scoped unbounded RX bounds/covers/controls. Full-only test functions may return early in lean runs. No physical qualification or entire-chip proof.',phase4_gate_complete=False),indent=2)+'\n')
    print('Candidate checkpoint validated:',len(negative),'actual baseline failures;',sum(positive.values()),'passing native test-function results; scoped PDR/covers/controls PASS')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--review',action='store_true')
    if parser.parse_args().review:review()
    else:prepare()
