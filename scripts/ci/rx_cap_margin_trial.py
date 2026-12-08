"""D-207/D-209: native repair trials and a clean combined-source layout.

Prefix trials preserve the successful official prefix. The combined source is
synthesized afresh and runs full native signoff, with identical flow substitutions,
timing constraints and acceptance gates. Official TT qualification remains separate.
"""
import argparse
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess
import sys

from functional_setup_frontier import parse_report
from official_timing_audit import sha
from protocol_replay import validate_metadata
from status_merge_screen import CORNERS, qualify_corner

SOURCE = 'b5909a0157f89657ae3877242b12af0d1715128a'
RUN = 47890149285
TOOLS = '79afbe46fc267e44c38d2e36814ee03293078acb'
PDK = 'e73adb4045731ddec21634146d536380057f6a26'
MARGIN = 'GRT_DESIGN_REPAIR_MAX_CAP_PCT'
ENGINE = '3.1.0.dev8'
WIRE_LENGTH = 'GRT_DESIGN_REPAIR_MAX_WIRE_LENGTH'
VARIANTS = {'cap40': (MARGIN, 10, 40), 'wire100': (WIRE_LENGTH, 200, 100)}
ROOT = Path(__file__).resolve().parents[2]


def load(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + '\n')


def one(root, pattern):
    matches = list(Path(root).glob(pattern))
    if len(matches) != 1:
        raise ValueError('Expected exactly one ' + pattern)
    return matches[0]


def trial_config(original, variant='cap40'):
    if (original.get('CLOCK_PERIOD') != 20
            or original.get('PNR_SDC_FILE') is not None
            or original.get('SIGNOFF_SDC_FILE') is not None
            or original.get('GRT_ALLOW_CONGESTION') is not False
            or original.get(MARGIN) != 10
            or original.get('meta', {}).get('librelane_version') != ENGINE):
        raise ValueError('Unexpected source physical policy or engine')
    meta = original['meta']
    if (meta.get('flow') != 'Classic' or meta.get('substituting_steps') != {
            '+OpenROAD.ResizerTimingPostGRT': 'OpenROAD.RepairAntennas'}):
        raise ValueError('Different native flow')
    # These two fields describe the saved run rather than its physical recipe.
    key, before, after = VARIANTS[variant]
    if original.get(key) != before:
        raise ValueError('Different original repair target')
    updated = dict(original, **{key: after})
    updated['meta'] = {k: v for k, v in meta.items()
                       if k not in ('step', 'librelane_version')}
    return updated


def rebase(value, old_root, candidate, old_pdk, pdk):
    if isinstance(value, dict):
        return {k: rebase(v, old_root, candidate, old_pdk, pdk) for k, v in value.items()}
    if isinstance(value, list):
        return [rebase(v, old_root, candidate, old_pdk, pdk) for v in value]
    if isinstance(value, str):
        return value.replace(old_root, str(candidate)).replace(old_pdk, str(pdk))
    return value


def state_views(state):
    paths = [Path(state[k]) for k in ('odb', 'def', 'nl', 'pnl', 'sdc')]
    for path in state.get('spef', {}).values():
        paths.append(Path(path))
    return {str(p): sha(p) for p in paths}


def invoke(config, output, pdk, state=None, *, start=None, stop=None):
    if output.exists():
        raise ValueError('Refusing to reuse trial output')
    # LibreLane validates --force-run-dir with exists=True before starting.
    # Preserve no-reuse semantics while supplying the required empty directory.
    output.mkdir(parents=True, exist_ok=False)
    argv = [sys.executable, '-m', 'librelane', '--docker-no-tty', '--dockerized',
            '--pdk-root', str(pdk), '--pdk', 'ihp-sg13cmos5l', '--manual-pdk',
            '--run-tag', output.name, '--force-run-dir', str(output),
            '--hide-progress-bar']
    if state is not None:
        argv += ['--with-initial-state', str(state)]
    if start:
        argv += ['--from', start]
    if stop:
        argv += ['--to', stop]
    subprocess.run(argv + [str(config)], cwd=ROOT, check=True)


def check_antenna(metrics):
    failures = []
    for key in ('antenna__violating__nets', 'antenna__violating__pins'):
        if type(metrics.get(key)) is not int or metrics[key] < 0:
            raise ValueError('Missing/invalid fresh antenna count: ' + key)
        if metrics[key]:
            failures.append(key)
    return failures


def check_overflow(log):
    totals = re.findall(r'(?m)^Total\s+\d+\s+\d+\s+[0-9.]+%\s+'
                        r'\d+\s*/\s*\d+\s*/\s*(\d+)\s*$', log)
    if not totals:
        raise ValueError('Missing native full-route overflow measurement')
    return int(totals[-1])


def fresh_extracted_metrics(log, corner):
    """Read new OpenSTA emissions rather than inherited state metrics."""
    required = {f'timing__{kind}__ws__corner:{corner}': 'F' for kind in ('setup', 'hold')}
    required.update({f'timing__{kind}_vio__count__corner:{corner}': 'I' for kind in ('setup', 'hold')})
    required.update({f'design__max_{kind}_violation__count__corner:{corner}': 'I'
                     for kind in ('slew', 'cap', 'fanout')})
    metrics = {}
    for kind, key, value in re.findall(r'^%OL_METRIC_([IF]) (\S+) (\S+)\s*$', log, re.M):
        if key not in required:
            continue
        if key in metrics or kind != required[key]:
            raise ValueError('Repeated or wrongly typed fresh metric: ' + key)
        metrics[key] = int(value) if kind == 'I' else float(value)
    if metrics.keys() != required.keys():
        raise ValueError('Missing fresh extracted corner metrics')
    return metrics


def parse_geometry(text):
    rows = {}
    for bit, drivers, loads, distance in re.findall(
            r'^OUTPUT (\d+) DRIVERS (\d+) LOADS (\d+) MAX_MANHATTAN_UM ([0-9.]+)\s*$', text, re.M):
        bit = int(bit)
        if bit in rows or int(drivers) != 1 or int(loads) != 1:
            raise ValueError('Unexpected SRAM output geometry topology')
        rows[bit] = float(distance)
    if set(rows) != set(range(16)):
        raise ValueError('Missing/duplicate SRAM output geometry')
    return rows


def audit_screen(config, state, physical, output, pdk, variant='cap40'):
    before = state_views(load(state))
    reports, failures = {}, []
    for corner in CORNERS:
        helper = 'sram_output_frontier.tcl' if variant == 'wire100' else 'functional_setup_frontier.tcl'
        cfg = dict(config, meta={'version': 1, 'flow': ['OpenROAD.STAMidPNR']},
                   PNR_CORNERS=[corner],
                   STA_EXTRA_CORNER_TCL_FILE=str(ROOT/'scripts/ci'/helper))
        path = output/(corner + '.json'); save(path, cfg)
        run = output/corner
        invoke(path, run, pdk, state)
        step = one(run, '*-openroad-stamidpnr')
        metrics = load(step/'or_metrics_out.json')  # fresh, never inherited metrics
        report = step/'functional_setup_frontier.rpt'
        functional = parse_report(report.read_text(), corner)
        failures += qualify_corner(metrics, functional, corner)
        reports[corner] = dict(functional=functional, metrics=metrics,
                               report_sha256=sha(report))
        if variant == 'wire100':
            geometry = parse_geometry((step/'sram_output_geometry.rpt').read_text())
            reports[corner]['sram_output_manhattan_um'] = geometry
            # A diagnostic admission guard, in addition to all unchanged gates:
            # prove the measured failing first hop actually shortened before DRT.
            if geometry[15] > 125:
                failures.append(corner + ' SRAM output15 first hop exceeds125um')
    path = output/'antenna.json'
    save(path, dict(config, meta={'version': 1, 'flow': ['OpenROAD.CheckAntennas']}))
    invoke(path, output/'antenna', pdk, state)
    antenna = load(one(output/'antenna', '*-openroad-checkantennas/or_metrics_out.json'))
    failures += check_antenna(antenna)
    timing = one(physical, '*-openroad-resizertimingpostgrt')
    overflow = check_overflow((timing/'openroad-resizertimingpostgrt.log').read_text())
    if overflow:
        failures.append('Global-routing overflow')
    diode = one(physical, '*-openroad-repairantennas-1/*-openroad-diodeinsertion/openroad-diodeinsertion.log')
    commands = re.findall(r'^\+ repair_antennas\b[^\n]*', diode.read_text(), re.M)
    if len(commands) != 1 or '-diode_only' not in commands[0] or '-allow_congestion' in commands[0]:
        raise ValueError('Unexpected native antenna routing policy')
    if state_views(load(state)) != before:
        raise ValueError('Read-only screen audits changed physical views')
    result = dict(screen_passed=not failures, failures=failures, corners=reports,
                  antenna=antenna, preceding_full_route_overflow=overflow,
                  unchanged_view_sha256=before, physical_qualified=False)
    save(output/'screen_result.json', result)
    if failures:
        raise ValueError('Pre-routing gates fail: ' + ', '.join(failures))
    return result


def validate_combined_source(candidate, reference, physical_inputs, bitsync_sha):
    """Permit exactly the reviewed BITSYNC expression and portable wire target."""
    if not {'src/config.json', 'src/trw_pin_bs.v'}.issubset(physical_inputs):
        raise ValueError('Incomplete combined physical source inventory')
    for name, digest in physical_inputs.items():
        if sha(reference/name) != digest:
            raise ValueError('Changed original physical source: ' + name)
        if name == 'src/trw_pin_bs.v':
            if sha(candidate/name) != bitsync_sha:
                raise ValueError('Different BITSYNC candidate')
        elif name == 'src/config.json':
            original = load(reference/name)
            if original.get(WIRE_LENGTH) != 200:
                raise ValueError('Different original wire target')
            if load(candidate/name) != dict(original, **{WIRE_LENGTH: 100}):
                raise ValueError('Combined config changes more than wire length')
        elif sha(candidate/name) != digest:
            raise ValueError('Unreviewed combined source input: ' + name)


def full_signoff_failures(metrics):
    keys = ['klayout__drc_error__count', 'design__critical_disconnected_pin__count',
            'design__power_grid_violation__count']
    keys += ['design__lvs_' + name + '__count' for name in (
        'device_difference', 'net_difference', 'property_fail', 'error',
        'unmatched_device', 'unmatched_net', 'unmatched_pin')]
    failures = []
    for key in keys:
        if type(metrics.get(key)) is not int or metrics[key] < 0:
            raise ValueError('Missing/invalid full native signoff count: ' + key)
        if metrics[key]: failures.append(key)
    return failures


def main(candidate, pdk, output, route, variant='cap40', fresh_source=False):
    candidate, pdk, output = [Path(p).resolve() for p in (candidate, pdk, output)]
    run = load(ROOT/'build/timing-source.json')
    if (run['id'] != RUN or run['head_sha'] != SOURCE or run['status'] != 'completed'
            or run['conclusion'] != 'success' or run['path'] != '.github/workflows/gds.yaml'):
        raise ValueError('Wrong original official run')
    candidate_sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=candidate, text=True).strip()
    expected_sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() if fresh_source else SOURCE
    if candidate_sha != expected_sha:
        raise ValueError('Wrong candidate source')
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=candidate/'tt', text=True).strip() != TOOLS:
        raise ValueError('Wrong original support-tools snapshot')
    receipt = load(ROOT/'docs/reports/phase4_rx_official_review.json')
    if receipt['source_sha'] != SOURCE or receipt['official_run'] != RUN:
        raise ValueError('Different reviewed physical source')
    reference = ROOT/'reference' if fresh_source else candidate
    if fresh_source:
        if variant != 'wire100': raise ValueError('Combined source requires wire100')
        if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=reference, text=True).strip() != SOURCE:
            raise ValueError('Wrong original source checkout')
        bs = load(ROOT/'docs/reports/phase4_bs_flag_candidate_review.json')
        validate_combined_source(candidate, reference, receipt['physical_inputs'],
                                bs['candidate_inputs_sha256']['build/bs-flag-candidate/src/trw_pin_bs.v'])
    else:
        for name, digest in receipt['physical_inputs'].items():
            if sha(candidate/name) != digest:
                raise ValueError('Changed source input: ' + name)
    physical = reference/'runs/wokwi'
    validate_metadata(run, load(physical/'final/commit_id.json'), expected_branch=run['head_branch'])
    if load(physical/'final/commit_id.json')['app'] != 'Tiny Tapeout main ' + TOOLS[:8]:
        raise ValueError('Different original support-tools app')
    pdk_id = load(ROOT/'submission/tt_submission/pdk.json')
    if pdk_id['PDK'] != 'ihp-sg13cmos5l' or pdk_id['PDK_VERSION'] != PDK:
        raise ValueError('Different original PDK')
    if importlib.metadata.version('librelane') != ENGINE:
        raise ValueError('Wrong installed engine')
    original = load(physical/'resolved.json')
    if Path(original['PDK_ROOT']).name != PDK:
        raise ValueError('Resolved PDK mismatch')
    config = trial_config(original, variant)
    old_root = '/home/runner/work/protocol-emulator-asic/protocol-emulator-asic'
    def bound(value):
        return rebase(value, old_root, candidate, original['PDK_ROOT'], pdk)
    config = bound(config)
    initial = None if fresh_source else one(physical, '*-openroad-repairdesignpostgrt/state_in.json')
    source = None if fresh_source else bound(load(initial))
    before = {} if fresh_source else state_views(source)
    output.mkdir(parents=True, exist_ok=False)
    state = None
    if not fresh_source:
        state = output/'initial.json'; save(state, source)
    path = output/'config.json'; save(path, config)
    key, before_target, after_target = VARIANTS[variant]
    save(output/'inputs.json', dict(official_run=RUN, source_sha=candidate_sha,
         reference_source_sha=SOURCE, fresh_synthesis=fresh_source, pdk=PDK,
         tools=TOOLS, engine=ENGINE, original_config_sha256=sha(physical/'resolved.json'),
         original_state_sha256=sha(initial) if initial else None, initial_views_sha256=before,
         variant=variant, physical_override={key: {'before': before_target, 'after': after_target}},
         diagnostic_only=True, official_workflow_changed=False))
    screen = output/'screen'
    invoke(path, screen, pdk, state, start=None if fresh_source else 'OpenROAD.RepairDesignPostGRT', stop='OpenROAD.STAMidPNR-3')
    final = one(screen, '*-openroad-stamidpnr-3/state_out.json')
    audit = output/'audit'; audit.mkdir()
    audit_screen(config, final, screen, audit, pdk, variant)
    if not fresh_source and state_views(source) != before:
        raise ValueError('Original physical prefix changed')
    if route:
        # Admission is solely the fresh all-corner screen above. All original
        # Classic checkers between detailed routing and extracted STA still run.
        route_config = dict(config, STA_EXTRA_CORNER_TCL_FILE=str(ROOT/'scripts/ci/functional_setup_frontier.tcl'))
        path = output/'route-config.json'; save(path, route_config)
        routed = output/'route'
        invoke(path, routed, pdk, final, start='OpenROAD.DetailedRouting',
               stop=None if fresh_source else 'OpenROAD.STAPostPNR')
        sta = one(routed, '*-openroad-stapostpnr')
        reports, failures, metrics = {}, [], {}
        for corner in CORNERS:
            fresh = fresh_extracted_metrics((sta/corner/'sta.log').read_text(), corner)
            metrics.update(fresh)
            report = sta/corner/'functional_setup_frontier.rpt'
            reports[corner] = parse_report(report.read_text(), corner)
            failures += qualify_corner(fresh, reports[corner], corner)
        # Native Classic antenna and detailed-route checker failures also stop
        # this invocation; read their counts from their own fresh outputs.
        antenna = load(one(routed, '*-openroad-checkantennas*/or_metrics_out.json'))
        failures += check_antenna(antenna)
        drc = load(one(routed, '*-openroad-detailedrouting/or_metrics_out.json'))
        key = 'route__drc_errors'
        if type(drc.get(key)) is not int or drc[key] < 0:
            raise ValueError('Missing/invalid detailed-routing DRC count')
        if drc[key]:
            failures.append(key)
        full_metrics, gds_sha = None, None
        if fresh_source:
            full_state = load(one(routed, '*-misc-reportmanufacturability/state_out.json'))
            full_metrics = full_state['metrics']
            failures += full_signoff_failures(full_metrics)
            gds = Path(full_state['gds'])
            if not gds.is_file() or not gds.stat().st_size:
                raise ValueError('Missing clean combined GDS output')
            gds_sha = sha(gds)
        save(output/'route_result.json', dict(extracted_gates_passed=not failures,
             failures=failures, functional_setup=reports, metrics=metrics,
             antenna=antenna, route_drc=drc[key], physical_qualified=False,
             full_native_signoff_performed=fresh_source, full_native_metrics=full_metrics,
             full_native_signoff_passed=fresh_source and not failures, gds_sha256=gds_sha,
             official_gds_passed=False, scope='Native repair/routing diagnostic; clean official hardening still required'))
        if failures:
            raise ValueError('Extracted trial gates fail: ' + ', '.join(failures))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', default='candidate')
    parser.add_argument('--pdk-root', default='/home/runner/pdk')
    parser.add_argument('--output', default='build/rx-cap-margin-trial')
    parser.add_argument('--route', action='store_true')
    parser.add_argument('--variant', choices=VARIANTS, default='cap40')
    parser.add_argument('--fresh-source', action='store_true')
    args = parser.parse_args()
    main(args.candidate, args.pdk_root, args.output, args.route, args.variant, args.fresh_source)
