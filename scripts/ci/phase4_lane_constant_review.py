"""Review only exact lane-baseline constants and enabled failure diagnostics.

This is source/evidence review, not additional exercised coverage or a formal
lane invariant proof. Every dynamic unreviewed direction remains unresolved.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from phase4_component_coverage_review import check_baseline_annotation
from phase4_coverage import ROOT, case_inventory, sha, validate_xml
from phase4_host_coverage_delta import counters

SCOPES = {
    'lane': ('src/trw_lane.v', 'tb_lane.u_lane', 'v_toggle/trw_lane'),
    'alu': ('src/trw_alu.v', 'tb_lane.u_lane.u_alu', 'v_toggle/trw_alu'),
}
MODULES = ['test_lane', 'test_response_contracts']


def dependencies():
    names = ['src/trw_lane.v', 'src/trw_alu.v', 'src/trw_defs.vh', 'src/trw_assert.vh',
             'test_internal/lane/tb_lane.v', 'test_internal/lane/Makefile',
             'test_internal/lane/test_lane.py', 'test_internal/lane/test_response_contracts.py',
             'programs/i2c_target_eeprom.trw', 'programs/i2c_target_eeprom_guard.trw',
             'programs/analysis/i2c_memory_response.json', 'spec/tripwire.yaml',
             'tools/tripwire_spec.py']
    for package in ['tripc', 'tripsim']:
        names += sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    return names


def rules():
    """Check exact reviewed expressions and assertion activation, fail closed."""
    checks = {
        'src/trw_alu.v': ["wire [15:0] emask = 16'hFFFF >> (4'd15 - f[7:4]);"],
        'src/trw_lane.v': [
            '`ifdef TRW_ASSERT_ON\n    wire take_unavail = |(in_take & ~in_avail);',
            'wire load_full    = |(out_load & out_valid & ~out_all_taken);',
            '`TRW_ASSERT(!take_unavail, "a lane takes an input that is not available")',
            '`TRW_ASSERT(!load_full, "a lane loads an output whose producer is not free (L7, F3)")',
        ],
        'src/trw_assert.vh': ['`elsif SIM_ASSERT\n`define TRW_ASSERT_ON',
                            '`define TRW_ASSERT(cond, msg) always @(posedge clk) if (rst_n && !(cond)) begin',
                            '$fatal(1); end'],
        'test_internal/lane/Makefile': ['COMPILE_ARGS += -I$(SRC_DIR) -DSIM_ASSERT'],
        'test_internal/lane/tb_lane.v': ['trw_lane u_lane ('],
    }
    for name, anchors in checks.items():
        text = (ROOT/name).read_text()
        if any(text.count(anchor) != 1 for anchor in anchors):
            raise ValueError('Review changed lane classification source: ' + name)
    return dict(mask_lsb='Always one: 0xFFFF shifted right by a four-bit amount in 0..15',
                diagnostics=['take_unavail', 'load_full'],
                diagnostic_scope='Expected false in the nine passing baseline tests at checked '
                'non-reset edges; these are enabled fatal assertion predicates, not general '
                'hardware constants or a new unbounded proof')


def classify(metadata):
    context = (metadata['f'], metadata.get('h'), metadata.get('page'))
    signal = metadata['o'].rsplit(':', 1)[0]
    if context == SCOPES['alu'] and signal == 'emask[0]':
        return 'constant_mask_lsb'
    if context == SCOPES['lane'] and signal in {'take_unavail', 'load_full'}:
        return 'enabled_assertion_failure_diagnostic'
    return 'unresolved'


def review(native):
    classes, unresolved, points = Counter(), Counter(), []
    if not native:
        raise ValueError('Empty lane counter inventory')
    for identity, hits in native.items():
        meta = dict(identity)
        if '*' in meta.get('h', ''):
            raise ValueError('Collapsed lane hierarchy needs separate review')
        if hits < 0:
            raise ValueError('Negative lane counter')
        if hits:
            continue
        reason = classify(meta)
        classes[reason] += 1
        if reason == 'unresolved':
            # Preserve the slot index in g_cond[i].s, removing only its bit.
            signal = re.sub(r'\[\d+\]$', '', meta['o'].rsplit(':', 1)[0])
            unresolved[(meta['f'], meta.get('h', ''), meta.get('page', ''), signal)] += 1
        else:
            points.append(dict(metadata=meta, classification=reason))
    zeros = sum(h == 0 for h in native.values())
    assert sum(classes.values()) == zeros
    return dict(native_direction_points=len(native), baseline_zero_directions=zeros,
                classifications=dict(sorted(classes.items())),
                explained_points=points,
                unresolved_by_signal=[dict(source=k[0], hierarchy=k[1], page=k[2],
                                           signal=k[3], zero_directions=v)
                                      for k, v in sorted(unresolved.items())],
                baseline_zero_review_complete=classes.get('unresolved', 0) == 0)


def main(recorded_root=ROOT):
    output = ROOT/'build/phase4-lane-constant-review.json'
    output.unlink(missing_ok=True)
    folder = ROOT/'build/phase4-coverage'
    manifest_path = folder/'combined-report.json'
    manifest = json.loads(manifest_path.read_text())
    check_baseline_annotation(manifest, json.loads(
        (ROOT/'docs/reports/phase4_combined_coverage.json').read_text()))
    before = {name: sha(ROOT/name) for name in dependencies()}
    if any(manifest['source_sha256'].get(name) != digest for name, digest in before.items()):
        raise ValueError('Lane review dependency changed since baseline')
    for name in ['lane.dat', 'lane.xml']:
        if sha(folder/name) != manifest['artifact_sha256'].get(name):
            raise ValueError('Raw lane evidence changed: ' + name)
    expected = case_inventory(ROOT/'test_internal/lane', MODULES)
    if len(expected) != 9:
        raise ValueError('Review changed lane test inventory')
    cases = validate_xml(folder/'lane.xml', expected)
    checked_rules = rules()
    result = review(counters((folder/'lane.dat').read_text(), recorded_root))
    for name in ['scripts/ci/phase4_lane_constant_review.py',
                 'scripts/ci/test_phase4_lane_constant_review.py',
                 'scripts/ci/phase4_component_coverage_review.py',
                 'scripts/ci/phase4_host_coverage_delta.py', 'scripts/ci/phase4_coverage.py']:
        before[name] = sha(ROOT/name)
    result.update(source_sha256=before, baseline_receipt_sha256=sha(manifest_path),
                  raw_sha256=sha(folder/'lane.dat'), xml_sha256=sha(folder/'lane.xml'),
                  recorded_source_root=str(recorded_root), passing_baseline_cases=cases,
                  reviewed_rules=checked_rules,
                  scope='Exact lane component native identities only. One structural mask '
                  'direction and four enabled assertion diagnostic directions are explained. '
                  'No counter removed, rewritten or credited as a new hit. Assertion predicates '
                  'are expected false at checked non-reset edges in the passing suite; '
                  'no global hardware-constant or formal lane-invariant claim. '
                  'All remaining dynamic stimulus gaps stay unresolved. '
                  'No chip/per-physical-instance or Phase 4 closure claim.',
                  phase4_gate_complete=False)
    output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k: result[k] for k in ['native_direction_points',
          'baseline_zero_directions', 'classifications', 'passing_baseline_cases']}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--recorded-source-root', type=Path, default=ROOT)
    main(parser.parse_args().recorded_source_root)
