"""D-207 must reject stale/partial gates and preserve the original recipe."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

import rx_cap_margin_trial as trial


def original():
    return dict(CLOCK_PERIOD=20, PNR_SDC_FILE=None, SIGNOFF_SDC_FILE=None,
                GRT_ALLOW_CONGESTION=False, GRT_DESIGN_REPAIR_MAX_CAP_PCT=10,
                GRT_DESIGN_REPAIR_MAX_WIRE_LENGTH=200,
                unrelated={'keep': [1, 2]},
                meta=dict(version=1, flow='Classic', step=None,
                          librelane_version=trial.ENGINE,
                          substituting_steps={'+OpenROAD.ResizerTimingPostGRT': 'OpenROAD.RepairAntennas'}))


def test_only_cap_target_changes():
    before = original(); saved = deepcopy(before)
    result = trial.trial_config(before)
    normalized = deepcopy(saved)
    normalized['meta'].pop('step'); normalized['meta'].pop('librelane_version')
    normalized[trial.MARGIN] = 40
    assert result == normalized and before == saved


def test_wire_trial_changes_only_length_and_keeps_stock_cap_target():
    before = original(); result = trial.trial_config(before, 'wire100')
    expected = trial.trial_config(before)
    expected[trial.MARGIN] = 10
    expected[trial.WIRE_LENGTH] = 100
    assert result == expected


@pytest.mark.parametrize('fault', ['none', 'missing', 'duplicate', 'multi_driver', 'multi_load', 'nonfinite'])
def test_geometry_requires_every_exact_output(fault):
    rows = [f'OUTPUT {bit} DRIVERS 1 LOADS 1 MAX_MANHATTAN_UM 100.000000' for bit in range(16)]
    if fault == 'missing': rows.pop()
    if fault == 'duplicate': rows.append(rows[-1])
    if fault == 'multi_driver': rows[-1] = rows[-1].replace('DRIVERS 1', 'DRIVERS 2')
    if fault == 'multi_load': rows[-1] = rows[-1].replace('LOADS 1', 'LOADS 2')
    if fault == 'nonfinite': rows[-1] = rows[-1].replace('100.000000', 'nan')
    if fault == 'none':
        assert trial.parse_geometry('\n'.join(rows))[15] == 100
    else:
        with pytest.raises(ValueError):trial.parse_geometry('\n'.join(rows))


def test_resume_command_keeps_docker_options_and_native_stage_range(tmp_path, monkeypatch):
    calls = []
    def validate_command(argv, **kw):
        # Match the real CLI's prerequisite, missed by the previous test stub.
        directory = Path(argv[argv.index('--force-run-dir')+1])
        assert directory.is_dir() and not list(directory.iterdir())
        calls.append((argv, kw))
    monkeypatch.setattr(trial.subprocess, 'run', validate_command)
    output = tmp_path/'new'
    trial.invoke(tmp_path/'config.json', output, tmp_path/'pdk', tmp_path/'state.json',
                 start='OpenROAD.RepairDesignPostGRT', stop='OpenROAD.STAMidPNR-3')
    argv, options = calls[0]
    assert argv.index('--docker-no-tty') < argv.index('--dockerized')
    assert argv[argv.index('--from')+1] == 'OpenROAD.RepairDesignPostGRT'
    assert argv[argv.index('--to')+1] == 'OpenROAD.STAMidPNR-3'
    assert argv[argv.index('--with-initial-state')+1] == str(tmp_path/'state.json')
    assert options == dict(cwd=trial.ROOT, check=True)
    with pytest.raises(ValueError, match='reuse'):
        trial.invoke(tmp_path/'config.json', output, tmp_path/'pdk', tmp_path/'state.json')
    assert len(calls) == 1


def test_fresh_flow_has_no_inherited_state_or_skipped_synthesis(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(trial.subprocess, 'run', lambda argv, **kw: calls.append(argv))
    trial.invoke(tmp_path/'config.json', tmp_path/'fresh', tmp_path/'pdk',
                 stop='OpenROAD.STAMidPNR-3')
    argv, = calls
    assert '--with-initial-state' not in argv and '--from' not in argv
    assert argv[argv.index('--to')+1] == 'OpenROAD.STAMidPNR-3'


@pytest.mark.parametrize('fault', ['none', 'bitsync', 'reference', 'clock', 'wire', 'other_rtl', 'missing_inventory'])
def test_combined_source_accepts_only_two_reviewed_changes(tmp_path, fault):
    reference = tmp_path/'reference'; candidate = tmp_path/'candidate'
    originals = {'src/trw_pin_bs.v': 'original', 'src/trw_pin_rx.v': 'fixed RX',
                 'src/config.json': json.dumps({trial.WIRE_LENGTH: 200, 'CLOCK_PERIOD': 20})}
    for name, text in originals.items():
        for root in [reference, candidate]:
            path = root/name; path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text)
    inputs = {name: trial.sha(reference/name) for name in originals}
    (candidate/'src/trw_pin_bs.v').write_text('reviewed BITSYNC fix')
    digest = trial.sha(candidate/'src/trw_pin_bs.v')
    config = {trial.WIRE_LENGTH: 100, 'CLOCK_PERIOD': 20}
    if fault == 'bitsync': (candidate/'src/trw_pin_bs.v').write_text('different fix')
    if fault == 'reference': (reference/'src/trw_pin_rx.v').write_text('different original')
    if fault == 'clock': config['CLOCK_PERIOD'] = 25
    if fault == 'wire': config[trial.WIRE_LENGTH] = 80
    if fault == 'other_rtl': (candidate/'src/trw_pin_rx.v').write_text('another change')
    if fault == 'missing_inventory': inputs.pop('src/trw_pin_bs.v')
    trial.save(candidate/'src/config.json', config)
    if fault == 'none':
        trial.validate_combined_source(candidate, reference, inputs, digest)
    else:
        with pytest.raises(ValueError): trial.validate_combined_source(candidate, reference, inputs, digest)


@pytest.mark.parametrize('fault', ['none', 'missing', 'bool', 'negative', 'violation'])
def test_full_native_signoff_never_accepts_missing_or_failed_checks(fault):
    keys = ['klayout__drc_error__count', 'design__critical_disconnected_pin__count',
            'design__power_grid_violation__count']
    keys += ['design__lvs_' + name + '__count' for name in (
        'device_difference', 'net_difference', 'property_fail', 'error',
        'unmatched_device', 'unmatched_net', 'unmatched_pin')]
    metrics = dict.fromkeys(keys, 0)
    if fault == 'missing': metrics.pop(keys[-1])
    if fault == 'bool': metrics[keys[-1]] = False
    if fault == 'negative': metrics[keys[-1]] = -1
    if fault == 'violation': metrics[keys[-1]] = 1
    if fault == 'none': assert trial.full_signoff_failures(metrics) == []
    elif fault == 'violation': assert trial.full_signoff_failures(metrics) == [keys[-1]]
    else:
        with pytest.raises(ValueError): trial.full_signoff_failures(metrics)


@pytest.mark.parametrize('key,value', [
    ('CLOCK_PERIOD', 25), ('PNR_SDC_FILE', 'relaxed.sdc'),
    ('SIGNOFF_SDC_FILE', 'relaxed.sdc'), ('GRT_ALLOW_CONGESTION', True),
    (trial.MARGIN, 40), ('meta', {'flow': 'Classic'})])
def test_different_physical_policy_rejected(key, value):
    config = original(); config[key] = value
    with pytest.raises(ValueError):
        trial.trial_config(config)


@pytest.mark.parametrize('field', ['flow', 'substituting_steps'])
def test_replaced_native_sequence_rejected(field):
    config = original(); config['meta'][field] = {} if field.endswith('steps') else []
    with pytest.raises(ValueError, match='native flow'):
        trial.trial_config(config)


def test_missing_or_nonzero_antenna_cannot_pass():
    good = dict(antenna__violating__nets=0, antenna__violating__pins=0)
    assert trial.check_antenna(good) == []
    for key in good:
        assert trial.check_antenna(dict(good, **{key: 1})) == [key]
        for value in (None, False, -1, '0'):
            with pytest.raises(ValueError):
                trial.check_antenna(dict(good, **{key: value}))


def test_last_full_route_overflow_controls_admission():
    def line(n):
        return f'Total    816230 282392 34.60%  0 / 0 / {n}\n'
    assert trial.check_overflow(line(0) + line(4)) == 4
    assert trial.check_overflow(line(9) + line(0)) == 0
    with pytest.raises(ValueError):
        trial.check_overflow('No new routing measurement')


def test_nested_paths_rebase_without_mutating_metrics():
    source = dict(odb='/old/repo/x.odb', spef={'slow': '/old/repo/x.spef'},
                  libs=['/old/pdk/cells.lib'], metrics={'count': 0})
    result = trial.rebase(source, '/old/repo', '/new/repo', '/old/pdk', '/new/pdk')
    assert result['odb'] == '/new/repo/x.odb'
    assert result['spef']['slow'] == '/new/repo/x.spef'
    assert result['libs'] == ['/new/pdk/cells.lib']
    assert result['metrics'] == {'count': 0}
    assert source['odb'] == '/old/repo/x.odb'


@pytest.mark.parametrize('fault', ['none', 'missing', 'duplicate', 'type', 'wrong_corner'])
def test_extracted_metrics_require_complete_new_emissions(fault):
    corner = trial.CORNERS[0]
    rows = [f'%OL_METRIC_F timing__{kind}__ws__corner:{corner} 0.146' for kind in ('setup', 'hold')]
    rows += [f'%OL_METRIC_I timing__{kind}_vio__count__corner:{corner} 0' for kind in ('setup', 'hold')]
    rows += [f'%OL_METRIC_I design__max_{kind}_violation__count__corner:{corner} 0' for kind in ('slew', 'cap', 'fanout')]
    if fault == 'missing': rows.pop()
    if fault == 'duplicate': rows.append(rows[-1])
    if fault == 'type': rows[-1] = rows[-1].replace('METRIC_I', 'METRIC_F')
    if fault == 'wrong_corner': rows[-1] = rows[-1].replace(corner, trial.CORNERS[1])
    if fault == 'none':
        metrics = trial.fresh_extracted_metrics('\n'.join(rows), corner)
        assert trial.qualify_corner(metrics, {'worst_reported_setup_slack_ns': 0.94}, corner) == []
    else:
        with pytest.raises(ValueError):
            trial.fresh_extracted_metrics('\n'.join(rows), corner)


@pytest.mark.parametrize('fault', ['none', 'cap', 'hold', 'missing_metric', 'wire_good', 'wire_unchanged'])
def test_screen_uses_fresh_corner_metrics(tmp_path, monkeypatch, fault):
    physical = tmp_path/'physical'; physical.mkdir()
    timing = physical/'1-openroad-resizertimingpostgrt'; timing.mkdir()
    (timing/'openroad-resizertimingpostgrt.log').write_text('Total 100 50 50.00% 0 / 0 / 0\n')
    diode = physical/'2-openroad-repairantennas-1'/'1-openroad-diodeinsertion'
    diode.mkdir(parents=True)
    (diode/'openroad-diodeinsertion.log').write_text('+ repair_antennas cell -diode_only\n')
    views = {}
    for key in ('odb', 'def', 'nl', 'pnl', 'sdc'):
        path = tmp_path/('input.' + key); path.write_text(key); views[key] = str(path)
    # Stale inherited metrics must not conceal a fresh capacitance failure.
    views['metrics'] = {'design__max_cap_violation__count': 0}
    state = tmp_path/'state.json'; state.write_text(json.dumps(views))
    output = tmp_path/'audit'; output.mkdir()
    def simulate(config, run, pdk, state):
        cfg = trial.load(config)
        if cfg['meta']['flow'] == ['OpenROAD.CheckAntennas']:
            step = run/'1-openroad-checkantennas'; step.mkdir(parents=True)
            trial.save(step/'or_metrics_out.json', dict(antenna__violating__nets=0, antenna__violating__pins=0))
            return
        corner, = cfg['PNR_CORNERS']
        step = run/'1-openroad-stamidpnr'; step.mkdir(parents=True)
        metrics = {}
        for kind in ('setup', 'hold'):
            metrics[f'timing__{kind}__ws__corner:{corner}'] = 0.1
            metrics[f'timing__{kind}_vio__count__corner:{corner}'] = 0
        for kind in ('slew', 'cap', 'fanout'):
            metrics[f'design__max_{kind}_violation__count__corner:{corner}'] = 0
        if fault == 'cap': metrics[f'design__max_cap_violation__count__corner:{corner}'] = 1
        if fault == 'hold': metrics[f'timing__hold__ws__corner:{corner}'] = 0.049
        if fault == 'missing_metric': del metrics[f'design__max_cap_violation__count__corner:{corner}']
        trial.save(step/'or_metrics_out.json', metrics)
        (step/'functional_setup_frontier.rpt').write_text(
            f'TRIPWIRE_FUNCTIONAL_SETUP {corner}\nFLOP_DATA_ENDPOINTS 20\nOUTPUT_ENDPOINTS 4\n 0.94 slack (MET)\n')
        if fault.startswith('wire_'):
            distance = 179.611 if fault == 'wire_unchanged' else 100
            (step/'sram_output_geometry.rpt').write_text('\n'.join(
                f'OUTPUT {bit} DRIVERS 1 LOADS 1 MAX_MANHATTAN_UM {distance:.6f}' for bit in range(16)))
    monkeypatch.setattr(trial, 'invoke', simulate)
    variant = 'wire100' if fault.startswith('wire_') else 'cap40'
    if fault in ['none', 'wire_good']:
        result = trial.audit_screen(original(), state, physical, output, Path('/pdk'), variant)
        assert result['screen_passed'] and result['physical_qualified'] is False
    else:
        with pytest.raises(ValueError):
            trial.audit_screen(original(), state, physical, output, Path('/pdk'), variant)
        if fault != 'missing_metric':
            assert not trial.load(output/'screen_result.json')['screen_passed']
