"""Review exact full-pin Boolean/encoding identities; retain dynamic gaps."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

from phase4_coverage import ROOT, sha
from phase4_component_coverage_review import check_baseline_annotation
from phase4_host_coverage_delta import counters

sys.path.insert(0, str(ROOT / 'tools'))
import tripwire_spec as S

SCOPES = {
    'bs': ('src/trw_pin_bs.v', 'tb_pin.u_unit.g_bs.u_bs', 'v_toggle/trw_pin_bs__U1_UB1'),
    'rx': ('src/trw_pin_rx.v', 'tb_pin.u_unit.u_rx', 'v_toggle/trw_pin_rx'),
    'unit': ('src/trw_pin_unit.v', 'tb_pin.u_unit', 'v_toggle/trw_pin_unit__pi1'),
}
INPUTS = ['src/trw_pin_bs.v', 'src/trw_pin_rx.v', 'src/trw_pin_unit.v',
          'src/trw_defs.vh', 'src/trw_assert.vh', 'test_internal/pin/tb_pin.v',
          'test_internal/pin/Makefile', 'spec/tripwire.yaml', 'tools/tripwire_spec.py']


def require(text, anchors, label):
    compact = re.sub(r'\s+', '', text)
    for anchor in anchors:
        if compact.count(re.sub(r'\s+', '', anchor)) != 1:
            raise ValueError('Review changed ' + label + ': ' + anchor)


def rules():
    bs = (ROOT / 'src/trw_pin_bs.v').read_text()
    rx = (ROOT / 'src/trw_pin_rx.v').read_text()
    unit = (ROOT / 'src/trw_pin_unit.v').read_text()
    require(bs, [
        "wire [15:0] st_second_data = (rb_ev && sync_ev) ? 16'h9001 : 16'hc001;",
        "wire [15:0] st_nd = rb_ev ? {1'b1, a_in, tmode != 2'd1, tmode == 2'd3, lcnt, 1'b0} : sync_ev ? 16'h9001 : 16'hc001;",
        'reg [10:0] lcnt;',
        'wire [15:0] st_wait_data = ld_stn ? st_second_data : st_nd;',
        'wire ld_fr = fr_want && rx_free;',
        'wire ld_sth = !fr_want && st_v && rx_free;',
        'wire ld_stn = !fr_want && !st_v && st_new && rx_free;',
        'assign rx_load = ld_fr || ld_sth || ld_stn;',
    ], 'BITSYNC encoding/release expression')
    require(rx, [
        'assign rx_load = live && want && rx_free;',
        'assign rx_tag = ev ? `TRW_TAG_EVENT : `TRW_TAG_DATA;',
    ], 'ordinary RX load/tag expression')
    if S.TAGS['EVENT'] != 2 or S.TAGS['DATA'] != 0:
        raise ValueError('Review changed DATA/EVENT tag encodings')
    require(unit, [
        '.rx_tag (tag_h)', '.rx_load (load_h)', '.rx_free (rx_free)',
        '.rx_load (load_b)', '.rx_free (rx_free && !load_h)',
        'assign rx_load = load_h || load_b;',
        "assign a_out = od ? 1'b0 : lvl;",
        'assign a_oe = od ? (en && !lvl) : en;',
        'wire od_drives_high = od && a_oe && a_out;',
        'wire load_not_free = rx_load && !rx_free;',
    ], 'unit Boolean identity/connection')
    # Literal alternatives share every bit except 12 and 14. This is not a
    # claim that the selector or those two genuinely dynamic bits are constant.
    alternatives = [0x9001, 0xc001]
    return dict(status_alternatives=alternatives,
                status_constant_mask=((1 << 16) - 1) ^ (alternatives[0] ^ alternatives[1]),
                status_high_bit=15, ordinary_rx_tag_zero_bit=0,
                boolean_diagnostics=['od_drives_high', 'load_not_free'])


def classify(metadata, reviewed):
    scope = next((name for name, identity in SCOPES.items()
                  if (metadata['f'], metadata.get('h'), metadata.get('page')) == identity), None)
    if scope is None:
        return 'unresolved'
    match = re.fullmatch(r'(\w+)(?:\[(\d+)\])?', metadata['o'].rsplit(':', 1)[0])
    if not match:
        return 'unresolved'
    signal, index = match[1], int(match[2] or 0)
    if scope == 'bs':
        if signal == 'st_second_data' and index < 16 and (reviewed['status_constant_mask'] >> index) & 1:
            return 'constant_status_encoding'
        if signal in {'st_nd', 'st_wait_data'} and index == reviewed['status_high_bit']:
            return 'constant_status_encoding'
    if ((scope == 'rx' and signal == 'rx_tag') or (scope == 'unit' and signal == 'tag_h')):
        if index == reviewed['ordinary_rx_tag_zero_bit']:
            return 'ordinary_rx_tag_zero_bit'
    if scope == 'unit' and signal in reviewed['boolean_diagnostics'] and index == 0:
        return 'boolean_diagnostic'
    return 'unresolved'


def main(recorded_root=ROOT):
    manifest_path = ROOT / 'build/phase4-coverage/combined-report.json'
    manifest = json.loads(manifest_path.read_text())
    check_baseline_annotation(manifest, json.loads(
        (ROOT / 'docs/reports/phase4_combined_coverage.json').read_text()))
    before = {name: sha(ROOT / name) for name in INPUTS}
    if any(manifest['source_sha256'].get(name) != digest for name, digest in before.items()):
        raise ValueError('Full-pin review dependency changed since baseline')
    path = ROOT / 'build/phase4-coverage/pin-full.dat'
    if sha(path) != manifest['artifact_sha256']['pin-full.dat']:
        raise ValueError('Raw full-pin counters changed')
    reviewed = rules()
    native = counters(path.read_text(), recorded_root)
    classes, unresolved = Counter(), Counter()
    for identity, hits in native.items():
        if hits:
            continue
        metadata = dict(identity)
        if '*' in metadata.get('h', ''):
            raise ValueError('Collapsed full-pin hierarchy needs separate review')
        reason = classify(metadata, reviewed)
        classes[reason] += 1
        if reason == 'unresolved':
            unresolved[metadata['f']] += 1
    zeros = sum(h == 0 for h in native.values())
    assert sum(classes.values()) == zeros
    for name in ['scripts/ci/phase4_full_pin_constant_review.py',
                 'scripts/ci/phase4_component_coverage_review.py',
                 'scripts/ci/phase4_host_coverage_delta.py', 'scripts/ci/phase4_coverage.py']:
        before[name] = sha(ROOT / name)
    result = dict(native_direction_points=len(native), baseline_zero_directions=zeros,
        classifications=dict(sorted(classes.items())), unresolved_by_file=dict(sorted(unresolved.items())),
        reviewed_rules=reviewed, source_sha256=before,
        baseline_receipt_sha256=sha(manifest_path), raw_sha256=sha(path),
        recorded_source_root=str(recorded_root),
        scope='Source-derived literal status-encoding bits, ordinary RX tag bit and '
        'two combinational Boolean diagnostics in the exact integrated FULL=1 '
        'pin baseline only. No counters removed or relabelled as observed. '
        'All state, timers, CRC, dynamic status and unreviewed signals remain '
        'unresolved. Not formal proof, chip/per-physical-instance closure or a Phase 4 pass.',
        phase4_gate_complete=False)
    output = ROOT / 'build/phase4-full-pin-constant-review.json'
    output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: result[key] for key in [
        'native_direction_points', 'baseline_zero_directions', 'classifications']}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--recorded-source-root', type=Path, default=ROOT)
    main(parser.parse_args().recorded_source_root)
