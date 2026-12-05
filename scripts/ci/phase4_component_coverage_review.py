"""Reconcile exact host/pad counter identities without removing zero counters."""
from collections import Counter
import argparse
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from phase4_coverage import ROOT, sha
from phase4_host_coverage_delta import HOST_INPUTS, counters
from phase4_toggle_gaps import classify


def contextual_reason(run, metadata):
    signal = metadata['o'].rsplit(':', 1)[0]
    match = re.fullmatch(r'(a_out|a_oe|n_out|n_oe|pin_a|pin_n|pad_out|pad_oe)\[(\d+)\]', signal)
    if (run == 'host' and metadata['f'] == 'src/trw_pins.v'
            and metadata.get('h') == 'tb_host.u_pins'
            and metadata.get('page') == 'v_toggle/trw_pins__N4' and match):
        widths = dict(a_out=4, a_oe=4, n_out=4, n_oe=4, pin_a=20, pin_n=20, pad_out=16, pad_oe=16)
        if int(match[2]) < widths[match[1]]:
            return 'fixture_constant'
    if (run == 'host' and metadata['f'] == 'src/trw_host.v'
            and metadata.get('h') == 'tb_host.u_host'
            and metadata.get('page') == 'v_toggle/trw_host__N2_NB4_NC9'):
        match = re.fullmatch(r'irq_st\[(\d+)\]', signal)
        if match and 4 <= int(match[1]) < 8:
            return 'parameter_constant'
        match = re.fullmatch(r'port_status_word\[(\d+)\]', signal)
        if match and 10 <= int(match[1]) < 16:
            # Zero padding for a valid selected port. Out-of-range mux values
            # are unobserved by rd_data, not claimed to be always zero.
            return 'guarded_padding'
    return 'unresolved'


def review(run, baseline, directed):
    if run not in {'host', 'pins'} or not directed:
        raise ValueError('Expected a reviewed component and directed observations')
    if any(baseline.keys() != dataset.keys() for dataset in directed.values()):
        raise ValueError('Native counter inventories differ')
    if any('*' in dict(identity).get('h', '') for identity in baseline):
        raise ValueError('Collapsed hierarchy needs a separate review')
    counts = Counter()
    reasons = Counter()
    unresolved = Counter()
    raw_new_hits = 0
    for identity, hits in baseline.items():
        if hits:
            continue
        meta = dict(identity)
        seen = any(dataset[identity] > 0 for dataset in directed.values())
        raw_new_hits += int(seen)
        source = Path(meta['f'])
        reason = (classify(source.name, meta['o'].rsplit(':', 1)[0])
                  if source.parent == Path('src') else 'unresolved')
        if reason != 'unresolved':
            category = 'structural_or_invariant'
            reasons[reason] += 1
        else:
            category = contextual_reason(run, meta)
            if category == 'unresolved' and seen:
                category = 'observed_in_directed'
        counts[category] += 1
        if category == 'unresolved':
            unresolved[meta['f'] + ':' + meta['o'].split('[')[0].split(':')[0]] += 1
    zeros = sum(h == 0 for h in baseline.values())
    assert sum(counts.values()) == zeros
    return dict(native_direction_points=len(baseline), baseline_zero_directions=zeros,
                classifications=dict(sorted(counts.items())), structural_reasons=dict(reasons),
                raw_previously_zero_with_new_hits=raw_new_hits,
                raw_still_zero=zeros - raw_new_hits,
                unresolved_by_signal=dict(sorted(unresolved.items())),
                baseline_zero_review_complete=counts['unresolved'] == 0)


def check_sources(baseline, receipt, required):
    current = receipt['source_sha256']
    for name in required:
        if name not in current or baseline.get(name) != current[name]:
            raise ValueError('Component dependency differs: ' + name)
    for name, digest in current.items():
        if sha(ROOT / name) != digest:
            raise ValueError('Directed source changed: ' + name)
    return current


def check_xml(path, expected):
    tree = ET.parse(path)
    cases = tree.findall('.//testcase')
    if (len(cases) != len(expected)
            or {(c.get('classname'), c.get('name')) for c in cases} != expected
            or any(tree.findall('.//' + tag) for tag in ['failure', 'error', 'skipped'])):
        raise ValueError('Incomplete directed simulation: ' + str(path))


def check_baseline_annotation(recorded, published):
    if (published.get('evidence_kind') != 'local Verilator run, 2026-12-04; not CI'
            or recorded != {k: v for k, v in published.items() if k != 'evidence_kind'}):
        raise ValueError('Historical baseline content differs beyond its local-evidence annotation')


def check_anchors():
    anchors = {
        'test_internal/host/tb_host.v': [
            ".a_out ({NU{1'b0}}), .a_oe ({NU{1'b0}}), .n_out ({NU{1'b0}}), .n_oe ({NU{1'b0}})",
            ".pin_a ({NU{5'd31}}), .pin_n ({NU{5'd31}})"],
        'src/trw_pins.v': ["HOSTPAD = 16'h0048", "pad_out = 16'd0;", "pad_oe  = 16'd0;",
                           'pin_a[5*u +: 5]} == i + 8', 'pin_n[5*u +: 5]} == i + 8'],
        'src/trw_host.v': ['if (g < NU)', "assign irq_st[g] = 1'b0;", "assign irq_st[7:6] = 2'd0;",
                          "= {6'd0, port_state[10*status_port +: 10]};",
                          'wire [15:0] port_status_word = port_status_words[16*r_pt[3:0] +: 16];',
                          'else if (r_pt < NC)                         rd_data = port_status_word;'],
    }
    for name, patterns in anchors.items():
        text = (ROOT / name).read_text()
        if any(text.count(pattern) != 1 for pattern in patterns):
            raise ValueError('Review changed coverage explanation source: ' + name)


def main(baseline_root=ROOT, directed_root=ROOT, reset_root=ROOT):
    folder = ROOT / 'build/phase4-coverage'
    manifest_path = folder / 'combined-report.json'
    manifest = json.loads(manifest_path.read_text())
    published_path = ROOT / 'docs/reports/phase4_combined_coverage.json'
    check_baseline_annotation(manifest, json.loads(published_path.read_text()))
    historical = manifest['source_sha256']
    classification = json.loads((ROOT / 'docs/reports/phase4_toggle_gap_classification.json').read_text())
    if sha(ROOT / 'scripts/ci/phase4_toggle_gaps.py') != classification['collector_sha256']:
        raise ValueError('Review changed structural classifier')
    check_anchors()
    current = {}
    evidence = {}
    expected_host = {('test_readback_extremes', 'test_boundary_extremes_and_every_write_select'),
                     ('test_transactions', 'test_owners_irq_masks_and_token_extremes')}
    for sim in ['icarus', 'verilator']:
        prefix = ROOT / ('build/phase4-host-directed-' + sim)
        xml = Path(str(prefix) + '.xml')
        check_xml(xml, expected_host)
        for kind in ['extremes', 'transactions']:
            path = Path(str(prefix) + '-' + kind + '.json')
            receipt = json.loads(path.read_text())
            current.update(check_sources(historical, receipt, HOST_INPUTS))
            evidence[sim + '_' + kind] = sha(path)
            if kind == 'transactions' and (receipt['units'], receipt['lanes'], receipt['ports']) != (4, 2, 9):
                raise ValueError('Review changed host parameters')
        evidence[sim + '_xml'] = sha(xml)
        evidence[sim + '_log'] = sha(Path(str(prefix) + '.log'))
    reset = json.loads((ROOT / 'docs/reports/phase4_pad_reset_witness.json').read_text())
    current.update(check_sources(historical, reset, ['src/trw_pins.v', 'src/trw_assert.vh',
        'src/trw_defs.vh', 'test_internal/pins/Makefile']))
    reset_dat = ROOT / 'build/phase4-pins-reset/coverage.dat'
    if sha(reset_dat) != reset['coverage_sha256']:
        raise ValueError('Reset coverage differs from accepted witness')
    raw_paths = {name: folder / (name + '.dat') for name in ['host', 'pins']}
    for name, path in raw_paths.items():
        if sha(path) != manifest['artifact_sha256'][name + '.dat']:
            raise ValueError('Historical counters changed: ' + name)
    directed_path = ROOT / 'build/phase4-host-directed/coverage.dat'
    result = dict(runs={
        'host': review('host', counters(raw_paths['host'].read_text(), baseline_root),
                       {'directed': counters(directed_path.read_text(), directed_root)}),
        'pins': review('pins', counters(raw_paths['pins'].read_text(), baseline_root),
                       {'live_reset': counters(reset_dat.read_text(), reset_root)})},
        source_sha256=current, reviewer_sha256=sha(__file__),
        parser_sha256=sha(ROOT / 'scripts/ci/phase4_host_coverage_delta.py'),
        structural_classifier_sha256=classification['collector_sha256'],
        structural_classification_receipt_sha256=sha(ROOT / 'docs/reports/phase4_toggle_gap_classification.json'),
        pad_reset_witness_sha256=sha(ROOT / 'docs/reports/phase4_pad_reset_witness.json'),
        baseline_receipt_sha256=sha(manifest_path),
        annotated_baseline_receipt_sha256=sha(published_path),
        historical_baseline_source_sha256=historical, directed_witness_sha256=evidence,
        recorded_source_roots=dict(baseline=str(baseline_root), directed=str(directed_root), reset=str(reset_root)),
        raw_sha256={**{name: sha(path) for name, path in raw_paths.items()},
                    'host_directed': sha(directed_path), 'pins_live_reset': sha(reset_dat)},
        scope='Exact native identity review of host and pins component datasets. '
        'All original zero counters and denominators retained. Constants, fixture '
        'tie-offs, parameter zeros, guarded padding and directed hits are separate. '
        'Initialization transitions remain included. No chip/physical-instance '
        'coverage transfer or whole Phase 4 acceptance.', phase4_gate_complete=False)
    for name in ['scripts/ci/phase4_component_coverage_review.py', 'scripts/ci/phase4_host_coverage_delta.py',
                 'scripts/ci/phase4_toggle_gaps.py', 'scripts/ci/phase4_coverage.py']:
        result['source_sha256'][name] = sha(ROOT / name)
    output = ROOT / 'build/phase4-component-coverage-review.json'
    output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result['runs'], indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline-source-root', type=Path, default=ROOT)
    parser.add_argument('--directed-source-root', type=Path, default=ROOT)
    parser.add_argument('--reset-source-root', type=Path, default=ROOT)
    args = parser.parse_args()
    main(args.baseline_source_root, args.directed_source_root, args.reset_source_root)
