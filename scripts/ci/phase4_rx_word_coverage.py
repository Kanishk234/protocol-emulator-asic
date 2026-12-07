"""Accept checked 16-bit RX observations against unchanged native inventories."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

from phase4_coverage import ROOT,sha,validate_xml
from phase4_host_coverage_delta import counters,compare
from phase4_component_coverage_review import check_baseline_annotation
from phase4_pin_config_coverage import COMMON
import phase4_lean_constant_review as lean
import phase4_full_pin_constant_review as full
from phase4_lean_state_review import validate_proof,classify as state_classify

INPUTS=COMMON+['scripts/ci/promoted_rtl.vlt','test_internal/pin/test_pin_rx_words.py']
WORDS=[0xffff,0,0xaaaa,0x5555,0x9601,0x69fe,0xffff,0]
EXPECTED={('test_pin_rx_words',f'test_linked_rx_16bit_words/order={order}') for order in [0,1]}


def validate_collector(data,is_full,order):
    if type(data.get('full')) is not bool or data['full']!=is_full:raise ValueError('Wrong RX parameter')
    for key,want in dict(order=order,words=8,bits=128).items():
        if type(data.get(key)) is not int or data[key]!=want:raise ValueError('Incomplete RX observations')
    if data.get('payloads')!=WORDS or any(type(v) is not int for v in data['payloads']):raise ValueError('Wrong RX payload inventory')
    expected=[[146+128*i,lean.S.TAGS['DATA'],word] for i,word in enumerate(WORDS)]
    if data.get('publications')!=expected or any(type(v) is not int for row in data['publications'] for v in row):
        raise ValueError('Wrong RX payload or publication clock')
    if set(data.get('source_sha256',{}))!=set(INPUTS):raise ValueError('Incomplete RX source bindings')


def classify_union(old,config,rx,source_rule,is_lean):
    compare(old,config);delta=compare(old,rx);classes=Counter()
    for identity,hits in old.items():
        if hits:continue
        meta=dict(identity)
        if '*' in meta.get('h',''):raise ValueError('Collapsed component identity')
        if config[identity]:reason='observed_config'
        elif rx[identity]:reason='observed_rx_additional'
        elif source_rule(meta)!='unresolved':reason='source_explanation'
        elif is_lean and state_classify(meta):reason='proved_disabled_state'
        else:reason='unresolved'
        classes[reason]+=1
    assert sum(classes.values())==delta['baseline_zero_directions']
    return dict(**delta,classifications=dict(sorted(classes.items())),
        observed_union=classes['observed_config']+classes['observed_rx_additional'],
        remaining_unresolved=classes['unresolved'])


def main(verilator):
    out=ROOT/'build/phase4-rx-word-review.json';out.unlink(missing_ok=True)
    proof_path=ROOT/'docs/reports/phase4_lean_disabled_state.json'
    validate_proof(json.loads(proof_path.read_text()))
    manifest_path=ROOT/'build/phase4-coverage/combined-report.json'
    baseline=json.loads(manifest_path.read_text())
    check_baseline_annotation(baseline,json.loads((ROOT/'docs/reports/phase4_combined_coverage.json').read_text()))
    directed_path=ROOT/'build/phase4-pin-config-review.json';directed=json.loads(directed_path.read_text())
    if directed['verifier_sha256']!=sha(ROOT/'scripts/ci/phase4_pin_config_coverage.py'):raise ValueError('Changed prior verifier')
    for n,h in directed['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed prior source')
    for n,h in directed['artifact_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed prior artifact')
    stamp={n:sha(ROOT/n) for n in INPUTS}
    if any(baseline['source_sha256'].get(n)!=stamp[n] for n in COMMON):raise ValueError('Changed shared native source')
    version=subprocess.check_output([str(verilator),'--version'],text=True).strip()
    if 'v5.052-80-g0bad0faca' not in version:raise ValueError('Wrong native coverage tool version')
    folder=ROOT/'build/phase4-rx-words';artifacts={};result={}
    for kind in ['full','lean']:
        for simulator in ['icarus','verilator']:
            xml=folder/f'{kind}-{simulator}.xml';validate_xml(xml,EXPECTED)
            artifacts[str(xml.relative_to(ROOT))]=sha(xml)
            for order in [0,1]:
                path=folder/f'{kind}-{simulator}-order{order}.json';data=json.loads(path.read_text())
                validate_collector(data,kind=='full',order)
                if data['source_sha256']!=stamp:raise ValueError('Changed RX run input')
                if simulator=='verilator' and (data['simulator']!='Verilator' or data['simulator_version']!='5.053 devel'):
                    raise ValueError('Wrong coverage simulator')
                if simulator=='icarus' and data['simulator']!='Icarus Verilog':raise ValueError('Wrong cross-check simulator')
                artifacts[str(path.relative_to(ROOT))]=sha(path)
        old=ROOT/f'build/phase4-coverage/pin-{kind}.dat';config=ROOT/f'build/phase4-pin-config/{kind}.dat';rx=folder/f'{kind}.dat'
        if sha(old)!=baseline['artifact_sha256'][f'pin-{kind}.dat']:raise ValueError('Original raw changed')
        for path in [old,config,rx]:artifacts[str(path.relative_to(ROOT))]=sha(path)
        rules=full.rules() if kind=='full' else lean.rules()
        source_rule=(lambda m:full.classify(m,rules)) if kind=='full' else (lambda m:lean.classify(m,rules))
        result[kind]=classify_union(counters(old.read_text()),counters(config.read_text()),counters(rx.read_text()),source_rule,kind=='lean')
    if stamp!={n:sha(ROOT/n) for n in INPUTS}:raise ValueError('RX sources changed during acceptance')
    result.update(source_sha256=stamp,artifact_sha256=artifacts,reviewer_sha256=sha(__file__),
        baseline_receipt_sha256=sha(manifest_path),prior_review_sha256=sha(directed_path),
        lean_state_proof_sha256=sha(proof_path),verilator_version=version,
        scope='Exact component identity union, disjoint observations/source/proof explanations; original counts retained. Not chip/wildcard credit, physical timing or Phase4 closure.',phase4_gate_complete=False)
    out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['full','lean']},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--verilator',type=Path,required=True)
    main(parser.parse_args().verilator)
