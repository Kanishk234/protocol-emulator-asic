"""Accept checked native configuration coverage without changing historical counts."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

from phase4_coverage import ROOT, sha, validate_xml
from phase4_component_coverage_review import check_baseline_annotation
from phase4_host_coverage_delta import counters, compare
import phase4_lean_constant_review as lean
import phase4_full_pin_constant_review as full

COMMON = ['src/trw_pin_cfg.v', 'src/trw_pin_io.v', 'src/trw_pin_tx.v', 'src/trw_pin_rx.v',
          'src/trw_pin_bs.v', 'src/trw_pin_unit.v', 'src/trw_defs.vh', 'src/trw_assert.vh',
          'test_internal/pin/tb_pin.v', 'test_internal/pin/Makefile',
          'test_internal/pin/pinlib.py', 'spec/tripwire.yaml', 'tools/tripwire_spec.py']
EXTRA = ['scripts/ci/promoted_rtl.vlt', 'test_internal/pin/test_pin_config_boundaries.py']
EXPECTED = {('test_pin_config_boundaries', 'test_configuration_storage_and_cached_boundaries')}


def validate_collector(data, is_full):
    count = 307 if is_full else 119
    if type(data.get('full')) is not bool or data['full'] != is_full:
        raise ValueError('Wrong pin configuration parameter')
    if any(type(data.get(k)) is not int or data[k] != v for k, v in
           dict(writes=201, checks=1206, stored_bits=count, rising_bits=count, falling_bits=count).items()):
        raise ValueError('Incomplete checked configuration observations')
    if set(data.get('source_sha256', {})) != set(COMMON+EXTRA):
        raise ValueError('Incomplete configuration source inventory')


def merge_review(baseline, directed, classify):
    result = compare(baseline, directed)  # Exact full native identity equality.
    classes, unresolved = Counter(), []
    for identity, hits in baseline.items():
        if hits:
            continue
        meta = dict(identity)
        if '*' in meta.get('h', ''):
            raise ValueError('Collapsed native instance cannot receive component credit')
        reason = 'newly_observed' if directed[identity] else classify(meta)
        classes[reason] += 1
        if reason == 'unresolved':
            unresolved.append(meta)
    assert sum(classes.values()) == result['baseline_zero_directions']
    result.update(classifications=dict(sorted(classes.items())), unresolved_points=unresolved,
                  baseline_zero_review_complete=classes.get('unresolved', 0) == 0)
    return result


def main(folder, verilator):
    output = ROOT/'build/phase4-pin-config-review.json'
    output.unlink(missing_ok=True)
    baseline_path = ROOT/'build/phase4-coverage/combined-report.json'
    baseline = json.loads(baseline_path.read_text())
    check_baseline_annotation(baseline, json.loads((ROOT/'docs/reports/phase4_combined_coverage.json').read_text()))
    version = subprocess.check_output([str(verilator), '--version'], text=True).strip()
    if 'v5.052-80-g0bad0faca' not in version:
        raise ValueError('Coverage tool differs from the recorded baseline')
    stamp = {name: sha(ROOT/name) for name in COMMON+EXTRA}
    if any(baseline['source_sha256'].get(n) != stamp[n] for n in COMMON):
        raise ValueError('Shared native coverage source changed')
    # This lint-only file was omitted from the old manifest. Both recorded Git
    # source revisions must supply its exact current bytes; never guess equality.
    for revision in baseline['source_revisions']:
        text = subprocess.check_output(['git', 'show', revision+':scripts/ci/promoted_rtl.vlt'], cwd=ROOT)
        if text != (ROOT/'scripts/ci/promoted_rtl.vlt').read_bytes():
            raise ValueError('Historical lint-control file changed')
    result = {}
    artifacts = {str(baseline_path.relative_to(ROOT)): sha(baseline_path)}
    for kind in ['full', 'lean']:
        collectors = []
        for simulator in ['icarus', 'verilator']:
            path = folder/(kind+'-'+simulator+'.json')
            data = json.loads(path.read_text())
            validate_collector(data, kind=='full')
            if data['source_sha256'] != stamp:
                raise ValueError('Changed directed-run source binding')
            if simulator=='verilator' and (data['simulator']!='Verilator' or data['simulator_version']!='5.053 devel'):
                raise ValueError('Mismatched runtime coverage tool')
            if simulator=='icarus' and data['simulator']!='Icarus Verilog':
                raise ValueError('Mismatched cross-check simulator')
            xml = folder/(kind+'-'+simulator+'.xml')
            validate_xml(xml, EXPECTED)
            artifacts[str(path.relative_to(ROOT))] = sha(path)
            artifacts[str(xml.relative_to(ROOT))] = sha(xml)
            collectors.append(data)
        old = ROOT/'build/phase4-coverage'/('pin-'+kind+'.dat')
        new = folder/(kind+'.dat')
        if sha(old) != baseline['artifact_sha256']['pin-'+kind+'.dat']:
            raise ValueError('Historical raw coverage changed')
        artifacts[str(old.relative_to(ROOT))] = sha(old)
        artifacts[str(new.relative_to(ROOT))] = sha(new)
        rules = full.rules() if kind=='full' else lean.rules()
        classifier = (lambda m: full.classify(m, rules)) if kind=='full' else (lambda m: lean.classify(m, rules))
        result[kind] = merge_review(counters(old.read_text()), counters(new.read_text()), classifier)
        result[kind]['collectors'] = collectors
    # Semantic controls must be actual simulator assertion failures, not missing
    # tools, import/compile errors, skipped cases or absence of results.
    controls = {}
    for name, marker in [('wrong_delta', 'sample_delta'), ('missing_stored_bit', 'dut.cfg.value')]:
        base = folder/'controls'/name
        tree = ET.parse(base/'results.xml')
        cases = tree.findall('.//testcase')
        log = (base/'run.log').read_text()
        if len(cases)!=1 or cases[0].find('failure') is None or cases[0].find('skipped') is not None:
            raise ValueError('Missing semantic control failure: '+name)
        if 'AssertionError' not in log or marker not in log:
            raise ValueError('Wrong semantic control failure: '+name)
        controls[name] = dict(status='FAIL', xml_sha256=sha(base/'results.xml'),
                              log_sha256=sha(base/'run.log'), mutated_source_sha256=sha(base/'src/trw_pin_cfg.v'))
    if stamp != {name: sha(ROOT/name) for name in COMMON+EXTRA}:
        raise ValueError('Configuration sources changed during acceptance')
    result.update(source_sha256=stamp, artifact_sha256=artifacts, semantic_controls=controls,
                  verifier_sha256=sha(__file__), verilator_version=version,
                  verilator_script_sha256=sha(verilator),
                  scope='Exact native full/lean identities reviewed separately. New configuration observations plus scoped source explanations; historical counters retained. No chip/per-instance, waveform, formal or Phase4 closure claim.',
                  phase4_gate_complete=False)
    output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k:{n:v for n,v in result[k].items() if n not in ['collectors','unresolved_points']} for k in ['full','lean']},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder',type=Path,default=ROOT/'build/phase4-pin-config')
    parser.add_argument('--verilator',type=Path,required=True)
    args=parser.parse_args()
    main(args.folder,args.verilator)
