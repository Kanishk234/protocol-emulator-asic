"""Overlay proved reset-qualified lean-state explanations on exact raw counters."""
import json
import re
from collections import Counter
from pathlib import Path

from phase4_coverage import ROOT,sha
from phase4_host_coverage_delta import counters,compare
from phase4_component_coverage_review import check_baseline_annotation
import phase4_lean_constant_review as lean

WIDTHS=dict(ct=25,cph=1,pt=12,ps=8,pl_ph=1)
PROOF_INPUTS={'src/trw_pin_tx.v','src/trw_defs.vh','scripts/formal_lean_disabled_state.py',
              'scripts/formal_channels.py','scripts/formal_i2c_prefix_composition.py'}


def validate_proof(receipt):
    if set(receipt.get('source_sha256',{}))!=PROOF_INPUTS:raise ValueError('Incomplete lean-state proof inputs')
    for name,digest in receipt['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed lean-state proof input: '+name)
    if receipt.get('parameters')!=dict(FULL=0,USE_LEVEL_CACHE=1,FRAC=8):raise ValueError('Wrong native TX parameters')
    if receipt.get('proved_zero_state_widths')!=WIDTHS or receipt.get('native_functional_text_unchanged') is not True:
        raise ValueError('Wrong state widths or changed native function')
    safety=receipt['proofs']['safety'];cover=receipt['proofs']['reachable']
    if safety['status']!='PASS' or safety['engine']!='abc pdr':raise ValueError('Missing unbounded lean-state proof')
    if cover['status']!='PASS' or len(cover['cover_steps'])!=2 or len(cover['witnesses_sha256'])!=2:
        raise ValueError('Missing live-traffic covers')
    for name in ['bad_reset','enable_carrier','enable_pulse']:
        control=receipt['mutation_controls'][name]
        if control['status']!='FAIL' or not control['witnesses_sha256']:raise ValueError('Missing state fault witness')


def classify(meta):
    if (meta['f'],meta.get('h'),meta.get('page'))!=lean.SCOPES['tx']:return None
    name=meta['o'].rsplit(':',1)[0]
    match=re.fullmatch(r'(\w+)(?:\[(\d+)\])?',name)
    if not match:return None
    signal,index=match[1],int(match[2] or 0)
    return signal if index<WIDTHS.get(signal,0) else None


def review(old,new,rules):
    inventory=compare(old,new)
    explained=Counter();before=0
    for identity,hits in old.items():
        if hits or new[identity]:continue
        meta=dict(identity)
        if lean.classify(meta,rules)!='unresolved':continue
        before+=1
        signal=classify(meta)
        if signal:explained[signal]+=1
    return dict(**inventory,prior_unresolved=before,additional_proof_explanations=sum(explained.values()),
        explained_by_signal=dict(sorted(explained.items())),remaining_unresolved=before-sum(explained.values()))


def main():
    output=ROOT/'build/phase4-lean-state-review.json';output.unlink(missing_ok=True)
    proof_path=ROOT/'docs/reports/phase4_lean_disabled_state.json'
    proof=json.loads(proof_path.read_text());validate_proof(proof)
    path=ROOT/'build/phase4-coverage/combined-report.json';baseline=json.loads(path.read_text())
    check_baseline_annotation(baseline,json.loads((ROOT/'docs/reports/phase4_combined_coverage.json').read_text()))
    directed_path=ROOT/'build/phase4-pin-config-review.json';directed=json.loads(directed_path.read_text())
    # The preceding acceptance helper binds all four passing simulators/XML,
    # controls and exact identities. Require its current source hash too.
    if directed['verifier_sha256']!=sha(ROOT/'scripts/ci/phase4_pin_config_coverage.py'):
        raise ValueError('Changed directed coverage verifier')
    for name,digest in directed['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed directed coverage source')
    for name,digest in directed['artifact_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed directed coverage artifact')
    for name in ['src/trw_pin_tx.v','src/trw_defs.vh']:
        if baseline['source_sha256'].get(name)!=proof['source_sha256'][name]:raise ValueError('Historical proof input mismatch')
    old_path=ROOT/'build/phase4-coverage/pin-lean.dat';new_path=ROOT/'build/phase4-pin-config/lean.dat'
    if sha(old_path)!=baseline['artifact_sha256']['pin-lean.dat']:raise ValueError('Changed original raw counters')
    result=review(counters(old_path.read_text()),counters(new_path.read_text()),lean.rules())
    if result['prior_unresolved']!=directed['lean']['classifications']['unresolved']:
        raise ValueError('Directed/source review classifications disagree')
    result.update(proof_receipt_sha256=sha(proof_path),directed_review_sha256=sha(directed_path),
        baseline_dat_sha256=sha(old_path),directed_dat_sha256=sha(new_path),
        source_sha256={n:sha(ROOT/n) for n in sorted(PROOF_INPUTS|{'scripts/ci/phase4_lean_state_review.py',
            'scripts/ci/phase4_lean_constant_review.py','scripts/ci/phase4_pin_config_coverage.py'})},
        scope='Exact lean TX instance/page only. Post-reset proved zero states explain retained zero directions; no new exercised hit, FULL=1, wildcard/chip transfer or whole coverage-gate claim.',phase4_gate_complete=False)
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='source_sha256'},indent=2))


if __name__=='__main__':main()
