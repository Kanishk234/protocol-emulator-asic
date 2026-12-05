"""Compare identical native host toggle points in two source-bound runs."""
import json
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

from phase4_coverage import ROOT, sha

HOST_INPUTS = ['src/trw_host.v', 'src/trw_spi.v', 'src/trw_sync.v', 'src/trw_pins.v',
               'src/trw_chan_prod.v', 'src/trw_defs.vh', 'src/trw_assert.vh',
               'spec/tripwire.yaml', 'tools/tripwire_spec.py',
               'test_internal/host/Makefile', 'test_internal/host/tb_host.v',
               'test_internal/host/test_host.py']


def shared_sources(baseline, directed, required):
    for name in required:
        if name not in baseline or name not in directed or baseline[name] != directed[name]:
            raise ValueError('Host dependency differs or is missing: ' + name)
    return {name: baseline[name] for name in required}


def counters(text, root=ROOT):
    result = {}
    for row in text.splitlines():
        if not row.startswith("C '"):
            continue
        key, value = row[3:].rsplit("' ", 1)
        meta = dict(part.split('\x02', 1) for part in key.split('\x01') if part)
        if meta.get('t') != 'toggle':
            continue
        path = Path(meta['f']).resolve()
        if not path.is_relative_to(root / 'src'):
            continue
        meta['f'] = str(path.relative_to(root))
        if meta['o'].rsplit(':', 1)[-1] not in ('0->1', '1->0'):
            raise ValueError('Unknown toggle direction')
        identity = tuple(sorted(meta.items()))
        if identity in result or int(value) < 0:
            raise ValueError('Duplicate point or negative counter')
        result[identity] = int(value)
    if not result:
        raise ValueError('No native project toggle points')
    return result


def compare(baseline, directed):
    if baseline.keys() != directed.keys():
        raise ValueError('Native counter inventory differs')
    missing = [identity for identity, hits in baseline.items() if not hits]
    observed = [identity for identity in missing if directed[identity] > 0]
    by_file = Counter(dict(identity)['f'] for identity in observed)
    return dict(native_direction_points=len(baseline), baseline_zero_directions=len(missing),
                previously_zero_now_observed=len(observed),
                still_zero_in_both=len(missing) - len(observed),
                observed_by_file=dict(sorted(by_file.items())))


def main():
    manifest_path = ROOT / 'build/phase4-coverage/combined-report.json'
    manifest = json.loads(manifest_path.read_text())
    baseline = ROOT / 'build/phase4-coverage/host.dat'
    directed = ROOT / 'build/phase4-host-extremes/coverage.dat'
    receipt = ROOT / 'build/phase4-host-extremes-verilator.json'
    xml = ROOT / 'build/phase4-host-extremes-verilator.xml'
    if sha(baseline) != manifest['artifact_sha256']['host.dat']:
        raise ValueError('Changed baseline counters')
    source = json.loads(receipt.read_text())
    checked = shared_sources(manifest['source_sha256'], source['source_sha256'], HOST_INPUTS)
    for name, digest in source['source_sha256'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Changed source: ' + name)
    tree = ET.parse(xml)
    cases = tree.findall('.//testcase')
    if (len(cases) != 1 or cases[0].get('classname') != 'test_readback_extremes'
            or cases[0].get('name') != 'test_boundary_extremes_and_every_write_select'
            or any(tree.findall('.//' + tag) for tag in ('failure', 'error', 'skipped'))):
        raise ValueError('Directed host witness is incomplete')
    result = compare(counters(baseline.read_text()), counters(directed.read_text()))
    result.update(scope='Exact native identity comparison, including hierarchy, page, '
                  'source location and bit direction. Component boundary stimulus only. '
                  'Baseline counters are retained; unrelated points are never pooled.',
                  baseline_receipt_sha256=sha(manifest_path), baseline_dat_sha256=sha(baseline),
                  directed_dat_sha256=sha(directed), directed_receipt_sha256=sha(receipt),
                  directed_xml_sha256=sha(xml), source_sha256=source['source_sha256'],
                  baseline_host_dependencies=checked,
                  reviewer_sha256=sha(__file__), phase4_gate_complete=False)
    (ROOT / 'build/phase4-host-extremes/delta.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: value for key, value in result.items() if key != 'source_sha256'}, indent=2))


if __name__ == '__main__':
    main()
