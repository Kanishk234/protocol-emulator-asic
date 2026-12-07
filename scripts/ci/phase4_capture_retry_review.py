"""Review the exact three fixture retries; retain original failures and counters."""
import copy
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

from phase4_coverage import ROOT, BLOCKS, expected_cases, sha, validate_xml, report
from phase4_host_coverage_delta import counters

CAPTURES={('test_capture_replay','test_real_'+name+'_capture') for name in ['uart','i2c','spi']}


def checked_cases(path):
    cases=ET.parse(path).getroot().findall('.//testcase')
    keys=[(case.get('classname'),case.get('name')) for case in cases]
    if len(keys)!=len(set(keys)):raise ValueError('Duplicate test identity')
    return dict(zip(keys,cases))


def combine_results(first,retry,expected):
    if set(first)!=expected or set(retry)!=CAPTURES:raise ValueError('Unexpected first/retry inventory')
    failed=set()
    for key,case in first.items():
        if case.find('error') is not None or case.find('skipped') is not None:
            raise ValueError('Unexpected error/skip in original run')
        if case.find('failure') is not None:failed.add(key)
    if failed!=CAPTURES:raise ValueError('Original failures differ from reviewed capture setup failures')
    for case in retry.values():
        if any(case.find(tag) is not None for tag in ['failure','error','skipped']):
            raise ValueError('Capture retry is not passing')
    suite=ET.Element('testsuite',name='reviewed-fixture-retry',tests=str(len(expected)),failures='0',errors='0',skipped='0')
    for key in sorted(expected):suite.append(copy.deepcopy(retry[key] if key in CAPTURES else first[key]))
    return suite


def merge_databases(first,retry):
    def parse(text):
        lines=text.splitlines()
        if not lines or lines[0]!='# SystemC::Coverage-3':raise ValueError('Unknown native coverage header')
        rows={}
        for line in lines[1:]:
            if not line:continue
            if not line.startswith("C '"):raise ValueError('Unknown native coverage record')
            key,value=line.rsplit("' ",1)
            if key in rows or int(value)<0:raise ValueError('Duplicate/negative coverage record')
            rows[key]=int(value)
        if not rows:raise ValueError('Empty coverage database')
        return rows
    a,b=parse(first),parse(retry)
    if a.keys()!=b.keys():raise ValueError('Retry changed compiled counter inventory')
    return '# SystemC::Coverage-3\n'+''.join(key+"' "+str(value+b[key])+'\n' for key,value in a.items())


def main():
    source=ROOT/'build/phase4-fixed-coverage'
    output=ROOT/'build/phase4-fixed-coverage-accepted';output.mkdir(parents=True,exist_ok=True)
    (output/'combined-report.json').unlink(missing_ok=True)
    manifest=json.loads((source/'inputs.json').read_text())
    for name,digest in manifest['input_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed simulation source: '+name)
    first=checked_cases(source/'chip-first.xml');retry=checked_cases(source/'chip-capture-retry.xml')
    suite=combine_results(first,retry,expected_cases())
    log=(source/'chip-first.log').read_text()
    if log.count('FileNotFoundError:')!=3 or any(float(first[key].get('sim_time_ns','-1'))!=0 for key in CAPTURES):
        raise ValueError('Original failures do not match the reviewed zero-time missing fixtures')
    retry_log=(source/'chip-capture-retry.log').read_text()
    if '-cc --exe' in retry_log:raise ValueError('Retry rebuilt the simulation binary')
    from capture_replay import manifest as capture_manifest, verified
    fixtures=capture_manifest()
    for name in fixtures['files']:verified(name)
    first_dat=(source/'chip-first.dat').read_text();retry_dat=(source/'chip-capture-retry.dat').read_text()
    merged=merge_databases(first_dat,retry_dat)
    # Check the exact project toggle identities too; no other-instance pooling.
    a,b,c=[counters(text) for text in [first_dat,retry_dat,merged]]
    if a.keys()!=b.keys() or any(c[key]!=a[key]+b[key] for key in a):
        raise ValueError('Merged project counter identities/hits differ')
    ET.ElementTree(suite).write(output/'chip.xml',encoding='unicode')
    (output/'chip.dat').write_text(merged)
    (output/'chip.log').write_text('Composite acceptance: 52 passing original cases plus three passing fixture retries.\n'
        'Original failures are retained in build/phase4-fixed-coverage/chip-first.{xml,log,dat}.\n'
        'This is not a single all-green simulator invocation. See capture-retry-review.json.\n')
    for name in ['inputs.json','blocks-inputs.json']+[name+ext for name in BLOCKS for ext in ['.xml','.log','.dat']]:
        shutil.copyfile(source/name,output/name)
    artifacts={str((source/name).relative_to(ROOT)):sha(source/name)
        for name in ['inputs.json','blocks-inputs.json']+['chip-'+part+ext for part in ['first','capture-retry'] for ext in ['.xml','.log','.dat']]}
    binary=source/'chip-sim/Vtop';compiled=source/'chip-sim/Vtop__verFiles.dat'
    for path in [binary,compiled]:artifacts[str(path.relative_to(ROOT))]=sha(path)
    receipt=dict(source_sha256=manifest['input_sha256'],artifacts_sha256=artifacts,
        capture_manifest_sha256=sha(ROOT/'test_internal/captures/manifest.json'),
        fixture_sha256={name:row['sha256'] for name,row in fixtures['files'].items()},
        reviewer_sha256=sha(__file__),initial_pass=52,initial_fixture_failures=3,retry_pass=3,
        original_failures_retained=True,single_all_green_invocation=False,
        scope='Exact 55-case source-bound union: original 52 passes plus three passing capture retries on the same compiled inventory. All raw attempts retained. No phase gate claim.',phase4_gate_complete=False)
    (output/'capture-retry-review.json').write_text(json.dumps(receipt,indent=2)+'\n')
    result=report(output,blocks=True)
    result['capture_retry_review_sha256']=sha(output/'capture-retry-review.json')
    result['single_all_green_chip_invocation']=False
    result['scope']+=' Chip results combine 52 original passes with three reviewed fixture retries; original failures retained.'
    (output/'combined-report.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
