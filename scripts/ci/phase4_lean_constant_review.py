"""Review explicit lean-instance constants; retain every other zero counter."""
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
    'cfg': ('src/trw_pin_cfg.v', 'tb_pin.u_cfg', 'v_toggle/trw_pin_cfg__F0'),
    'unit': ('src/trw_pin_unit.v', 'tb_pin.u_unit', 'v_toggle/trw_pin_unit__UB1_U1_UD1_UC1'),
    'tx': ('src/trw_pin_tx.v', 'tb_pin.u_unit.u_tx', 'v_toggle/trw_pin_tx__U1'),
}


def rules():
    fields = {f for names, _ in S.PIN_FEATURES.values() for f in names}
    core = sum(((1 << width) - 1) << bit for name, (bit, width, _) in S.PIN_CFG_FIELDS.items()
               if name not in fields)
    header = (ROOT / 'src/trw_defs.vh').read_text()
    match = re.search(r"`define TRW_PC_MASK_CORE 352'h([0-9a-f]+)", header)
    if not match or int(match[1], 16) != core:
        raise ValueError('Generated core mask differs from spec fields')
    unit = (ROOT / 'src/trw_pin_unit.v').read_text()
    widths = {}
    for field in sorted(fields):
        bit, width, _ = S.PIN_CFG_FIELDS[field]
        shape = rf'\[{width-1}:0\]\s*' if width > 1 else ''
        macro = 'TRW_PC_' + field.upper()
        index = f'`{macro}_MSB:`{macro}_LSB' if width > 1 else f'`{macro}_LSB'
        pattern = rf'\bwire\s+{shape}{field}\s*=\s*cfg\[{re.escape(index)}\];'
        if len(re.findall(pattern, unit)) != 1 or core & (((1 << width) - 1) << bit):
            raise ValueError('Review changed optional field connection: ' + field)
        widths[field] = width
    branch = re.search(r'end else begin : g_nobs(.*?)\n\s*end\n\s*endgenerate', unit, re.S)
    if not branch:
        raise ValueError('Missing explicit no-BITSYNC branch')
    ties = {name: int(width) for name, width in
            re.findall(r"assign\s+(\w+)\s*=\s*(\d+)'[bdh]0\s*;", branch[1])}
    if len(ties) != 15:
        raise ValueError('Review changed no-BITSYNC constant outputs')
    cfg = (ROOT / 'src/trw_pin_cfg.v').read_text()
    anchors = [
        "STORE = `TRW_PC_MASK_CORE | ((FULL != 0) ? OPT : {`TRW_PC_BITS{1'b0}})",
        "assign cfg[16*w + b] = 1'b0;", "assign cfg[16*w +: 16] = 16'h0000;",
        "assign carrier_active = 1'b0;", "assign bitsync_active = 1'b0;",
    ]
    if any(cfg.count(anchor) != 1 for anchor in anchors):
        raise ValueError('Review changed lean configuration mask implementation')
    bench = (ROOT / 'test_internal/pin/tb_pin.v').read_text()
    for anchor in ['trw_pin_cfg #(.FULL (FULL))', '.FULL (FULL), .FRAC (FRAC), .RX_EVENT_TX_FENCE(RX_EVENT_TX_FENCE), .USE_MERGED_LEVEL(1)',
                   '.USE_LEVEL_CACHE(1), .USE_BITSYNC_ACTIVE(1), .USE_SAMPLE_DELTA(1)']:
        if bench.count(anchor) != 1:
            raise ValueError('Review changed integrated lean harness')
    # This review is for the maintained default harness, not either
    # optional producer/fence experiment. The exact historical hashes in
    # main() still reject drift from the recorded baseline.
    opt_in_anchors = [
        'parameter EXTRA_SLOT = 0,',
        'parameter RX_EVENT_TX_FENCE = 0',
        'assign free = !p_valid || all_taken;',
    ]
    if any(bench.count(anchor) != 1 for anchor in opt_in_anchors):
        raise ValueError('Review changed default lean harness opt-in controls')
    if unit.count('parameter RX_EVENT_TX_FENCE = 0,') != 1:
        raise ValueError('Review changed default lean harness opt-in controls')
    for name in ['carrier_active', 'bitsync_active']:
        if bench.count(f'.{name} ({name})') != 2:
            raise ValueError('Review changed cached feature connection')
    tx_fields = set(S.PIN_FEATURES['pulse'][0]) | set(S.PIN_FEATURES['carrier'][0])
    for name in tx_fields:
        if unit.count(f'.{name} ({name})') != 1:
            raise ValueError('Review changed TX optional field connection')

    # Review only combinational consequences of the existing FULL=0 mask and
    # literal feature gates. State such as pt/ps/ct/cph is deliberately absent.
    tx = (ROOT / 'src/trw_pin_tx.v').read_text()
    compact_tx = re.sub(r'\s+', '', tx)
    compact_unit = re.sub(r'\s+', '', unit)
    compact_bench = re.sub(r'\s+', '', bench)
    tx_anchors = [
        'parameter FULL = 0,',
        'wire m_pulse = (FULL != 0) && (txmode == `TRW_PCE_TXMODE_PULSE);',
        'wire car_on = (FULL != 0) && carrier_active;',
        'wire car_out_on = (FULL != 0) && carrier_active_q;',
        "wire cph_next = (!car_on || !nlvx[0] || !lvx) ? 1'b0 : (ct[24:9] == 16'd0) ? !cph : cph;",
        'wire pl_first = p_bit ? sym1_first : sym0_first;',
        'wire [11:0] p_t1 = p_bit ? sym1_t1 : sym0_t1;',
        'wire [11:0] p_t2 = p_bit ? sym1_t2 : sym0_t2;',
        'wire [11:0] p_tn = pl_ph ? p_t2 : p_t1;',
        "wire p_t2one = (p_t2 == 12'd0) || ((p_t2 == 12'd1) && (presc == 8'd0));",
        "wire p_tail = m_pulse && p_act && !pl_ph && (rem == 5'd0);",
        "wire p_lastb = m_pulse && fire && pl_ph && (rem == 5'd1);",
        "wire pb1 = m_pulse && fire && !pl_ph && (rem != 5'd0);",
        'wire pb2 = m_pulse && fire && pl_ph;',
        "wire pb_end = m_pulse && fire && !pl_ph && (rem == 5'd0);",
    ]
    for anchor in tx_anchors:
        if compact_tx.count(re.sub(r'\s+', '', anchor)) != 1:
            raise ValueError('Review changed lean combinational TX expression: ' + anchor)
    unit_anchors = [
        'wire bs_on = USE_BITSYNC_ACTIVE ? bitsync_active : (FULL != 0) '
        '&& (txmode == `TRW_PCE_TXMODE_BITSYNC) && (rxmode == `TRW_PCE_RXMODE_BITSYNC);',
        'wire se0 = bs_on && se0_b;',
    ]
    for anchor in unit_anchors:
        if compact_unit.count(re.sub(r'\s+', '', anchor)) != 1:
            raise ValueError('Review changed lean combinational unit expression: ' + anchor)
    if (compact_bench.count('wirebitsync_next=(FULL!=0)&&') != 1
            or compact_bench.count('.bitsync_next(bitsync_next)') != 1):
        raise ValueError('Review changed FULL-gated next-mode connection')
    derived = {
        'tx': {name: dict(width=width, value=value) for name, width, value in [
            ('m_pulse', 1, 0), ('car_on', 1, 0), ('car_out_on', 1, 0),
            ('g_level_cache.cph_next', 1, 0), ('pl_first', 1, 0),
            ('p_t1', 12, 0), ('p_t2', 12, 0), ('p_tn', 12, 0),
            ('p_t2one', 1, 1), ('p_tail', 1, 0), ('p_lastb', 1, 0),
            ('pb1', 1, 0), ('pb2', 1, 0), ('pb_end', 1, 0)]},
        'unit': {name: dict(width=1, value=0) for name in ['bs_on', 'se0', 'bitsync_next']},
    }
    return dict(core_mask=core, optional_widths=widths, no_bitsync_ties=ties,
                tx_optional_fields=sorted(tx_fields), derived_constants=derived)


def classify(metadata, reviewed):
    scope = next((name for name, identity in SCOPES.items()
                  if (metadata['f'], metadata.get('h'), metadata.get('page')) == identity), None)
    if scope is None:
        return 'unresolved'
    signal = metadata['o'].rsplit(':', 1)[0]
    match = re.fullmatch(r'([\w.]+)(?:\[(\d+)\])?', signal)
    if not match:
        return 'unresolved'
    name, index = match[1], int(match[2] or 0)
    if name == 'cfg' and scope in {'cfg', 'unit'} and index < 352:
        return 'masked_configuration_bit' if not (reviewed['core_mask'] >> index) & 1 else 'unresolved'
    width = reviewed['optional_widths'].get(name, 0)
    if index < width and (scope == 'unit' or (scope == 'tx' and name in reviewed['tx_optional_fields'])):
        return 'masked_optional_field'
    if name in {'carrier_active', 'bitsync_active'} and scope in {'cfg', 'unit', 'tx'} and index == 0:
        if scope != 'tx' or name == 'carrier_active':
            return 'disabled_cached_feature'
    if scope == 'unit' and index < reviewed['no_bitsync_ties'].get(name, 0):
        return 'explicit_no_bitsync_output'
    derived = reviewed['derived_constants'].get(scope, {}).get(name)
    if derived and index < derived['width']:
        return 'disabled_feature_expression'
    return 'unresolved'


def main(recorded_root=ROOT):
    manifest_path = ROOT / 'build/phase4-coverage/combined-report.json'
    manifest = json.loads(manifest_path.read_text())
    check_baseline_annotation(manifest, json.loads((ROOT / 'docs/reports/phase4_combined_coverage.json').read_text()))
    inputs = ['src/trw_pin_cfg.v', 'src/trw_pin_unit.v', 'src/trw_pin_tx.v', 'src/trw_defs.vh',
              'src/trw_assert.vh', 'test_internal/pin/tb_pin.v', 'test_internal/pin/Makefile',
              'spec/tripwire.yaml', 'tools/tripwire_spec.py']
    before = {name: sha(ROOT / name) for name in inputs}
    if any(manifest['source_sha256'].get(name) != digest for name, digest in before.items()):
        raise ValueError('Lean review dependency changed since baseline')
    path = ROOT / 'build/phase4-coverage/pin-lean.dat'
    if sha(path) != manifest['artifact_sha256']['pin-lean.dat']:
        raise ValueError('Raw lean counters changed')
    reviewed = rules()
    native = counters(path.read_text(), recorded_root)
    classes, unresolved = Counter(), Counter()
    for identity, hits in native.items():
        if hits:
            continue
        metadata = dict(identity)
        if '*' in metadata.get('h', ''):
            raise ValueError('Collapsed lean hierarchy needs separate review')
        reason = classify(metadata, reviewed)
        classes[reason] += 1
        if reason == 'unresolved':
            unresolved[metadata['f']] += 1
    zeros = sum(h == 0 for h in native.values())
    assert sum(classes.values()) == zeros
    for name in ['scripts/ci/phase4_lean_constant_review.py', 'scripts/ci/phase4_component_coverage_review.py',
                 'scripts/ci/phase4_host_coverage_delta.py', 'scripts/ci/phase4_coverage.py']:
        before[name] = sha(ROOT / name)
    stored_rules = {k: v for k, v in reviewed.items() if k != 'core_mask'}
    stored_rules['core_mask_hex'] = hex(reviewed['core_mask'])
    result = dict(native_direction_points=len(native), baseline_zero_directions=zeros,
        classifications=dict(sorted(classes.items())), unresolved_by_file=dict(sorted(unresolved.items())),
        reviewed_rules=stored_rules, source_sha256=before, baseline_receipt_sha256=sha(manifest_path),
        raw_sha256=sha(path), recorded_source_root=str(recorded_root),
        scope='Source-derived constants in the exact integrated FULL=0 pin baseline only. '
        'Optional cfg fields are physically masked; cached feature flags and no-BITSYNC '
        'outputs have explicit constant branches; reviewed combinational feature expressions '
        'follow those masks and literal FULL gates. No counters removed or credited as hits. '
        'Timers, other state and every unreviewed signal remain unresolved. '
        'Not a formal proof, full-unit/physical-instance closure or whole Phase 4 pass.',
        phase4_gate_complete=False)
    output = ROOT / 'build/phase4-lean-constant-review.json'
    output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ['native_direction_points', 'baseline_zero_directions', 'classifications']}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--recorded-source-root', type=Path, default=ROOT)
    main(parser.parse_args().recorded_source_root)
