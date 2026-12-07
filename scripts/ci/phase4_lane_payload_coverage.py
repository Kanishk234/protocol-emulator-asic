"""Accept checked all-slot native lane payload observations against original IDs."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
from phase4_coverage import ROOT, sha, validate_xml
from phase4_host_coverage_delta import counters, compare
from phase4_component_coverage_review import check_baseline_annotation
from phase4_lane_constant_review import rules, classify

INPUTS = ['src/trw_lane.v', 'src/trw_alu.v', 'src/trw_defs.vh', 'src/trw_assert.vh',
    'test_internal/lane/test_lane_payloads.py', 'test_internal/lane/test_lane.py',
    'test_internal/lane/tb_lane.v', 'test_internal/lane/Makefile',
    'spec/tripwire.yaml', 'tools/tripwire_spec.py']
EXPECTED = {('test_lane_payloads', 'test_all_slot_wide_payloads')}


def validate_collector(data):
    for name, expected in dict(host_checks=20, forwards=960, constants=1440).items():
        if type(data.get(name)) is not int or data[name] != expected: raise ValueError('Incomplete lane observations')
    if set(data.get('source_sha256', {})) != set(INPUTS): raise ValueError('Incomplete lane sources')


def review(old, new):
    delta = compare(old, new); classes = Counter()
    for key, value in old.items():
        if value: continue
        meta = dict(key)
        if '*' in meta.get('h', ''): raise ValueError('Collapsed native lane identity')
        classes['observed_payloads' if new[key] else classify(meta)] += 1
    assert sum(classes.values()) == delta['baseline_zero_directions']
    return dict(**delta, classifications=dict(sorted(classes.items())), remaining_unresolved=classes['unresolved'])


def main(verilator):
    output = ROOT / 'build/phase4-lane-payload-review.json'; output.unlink(missing_ok=True)
    manifest_path = ROOT / 'build/phase4-coverage/combined-report.json'; baseline = json.loads(manifest_path.read_text())
    check_baseline_annotation(baseline, json.loads((ROOT / 'docs/reports/phase4_combined_coverage.json').read_text()))
    stamp = {name: sha(ROOT / name) for name in INPUTS}
    for name in INPUTS:
        if name.endswith('test_lane_payloads.py'): continue
        if baseline['source_sha256'].get(name) != stamp[name]: raise ValueError('Changed baseline input: '+name)
    version = subprocess.check_output([str(verilator), '--version'], text=True).strip()
    if 'v5.052-80-g0bad0faca' not in version: raise ValueError('Wrong coverage tool')
    folder = ROOT / 'build/phase4-lane-payloads'; artifacts = {}
    for simulator in ['icarus', 'verilator']:
        xml = folder / f'{simulator}.xml'; validate_xml(xml, EXPECTED)
        path = folder / f'{simulator}.json'; data = json.loads(path.read_text()); validate_collector(data)
        if data['source_sha256'] != stamp: raise ValueError('Changed run sources')
        if simulator == 'verilator' and (data['simulator'], data['simulator_version']) != ('Verilator', '5.053 devel'): raise ValueError('Wrong coverage simulator')
        if simulator == 'icarus' and data['simulator'] != 'Icarus Verilog': raise ValueError('Wrong cross-check simulator')
        for p in [xml, path]: artifacts[str(p.relative_to(ROOT))] = sha(p)
    old = ROOT / 'build/phase4-coverage/lane.dat'; new = folder / 'lane.dat'
    if sha(old) != baseline['artifact_sha256']['lane.dat']: raise ValueError('Changed original counters')
    for p in [old, new]: artifacts[str(p.relative_to(ROOT))] = sha(p)
    checked_rules = rules(); result = review(counters(old.read_text()), counters(new.read_text()))
    if stamp != {name: sha(ROOT / name) for name in INPUTS}: raise ValueError('Changed acceptance inputs')
    result.update(source_sha256=stamp, artifact_sha256=artifacts, reviewer_sha256=sha(__file__),
        baseline_receipt_sha256=sha(manifest_path), classification_rules=checked_rules, verilator_version=version,
        scope='Exact native lane component IDs. Checked STEP forwarding/constant/register cases with free outputs; original counters retained. No chip transfer, new routine/backpressure proof or Phase4 closure.', phase4_gate_complete=False)
    output.write_text(json.dumps(result, indent=2)+'\n'); print(json.dumps({name: result[name] for name in ['native_direction_points','baseline_zero_directions','classifications','remaining_unresolved']}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--verilator', type=Path, required=True)
    main(parser.parse_args().verilator)
