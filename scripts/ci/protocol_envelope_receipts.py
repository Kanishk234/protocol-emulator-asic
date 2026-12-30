"""Fail-closed roster and differential receipt check for issue #12.

Each run retains raw simulator/pytest log, XML and normalized JSON. Exploratory
wire failures are observations, not successful rows. Native/native differences
fail qualification; model/native differences are explicitly reported since the
physical host and model service premises differ.
"""
import argparse
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
MATRIX = json.loads((ROOT / 'test_internal/chip/protocol_envelope_matrix_v2.json').read_text())
MARKERS = {'UART_ENVELOPE': 'uart', 'SPI_ENVELOPE': 'spi',
           'I2C_ENVELOPE': 'i2c', 'ENVELOPE_MIXED': 'mixed'}


def key(lane, row, config):
    name = row.get('case_id', row.get('case'))
    if config == 'model' and lane in ('uart', 'spi'):
        return f'{lane}/{name}/cadence{row.get("fire_period", row.get("model_fire_period"))}'
    return f'{lane}/{name}'


def expected(config):
    keys = []
    if config in ('default', 'model'):
        for lane in ('uart', 'spi'):
            for row in MATRIX[lane]['rows']:
                name = row.get('case_id', row.get('name'))
                if config == 'model':
                    keys.extend(f'{lane}/{name}/cadence{c}' for c in MATRIX['model']['uart_spi_cadences'])
                else:
                    keys.append(f'{lane}/{name}')
    if config in ('default', 'no_fence', 'model'):
        keys.extend('i2c/' + r['name'] for r in MATRIX['i2c']['no_fence' if config == 'no_fence' else 'default'])
    if config in ('default', 'split', 'model'):
        keys.extend('mixed/' + r['case_id'] for r in MATRIX['mixed']['rows'])
    if config == 'model':
        keys.append('mixed/' + MATRIX['mixed']['model_overload_case'])
    return set(keys)


def collect(log, xml, config, simulator):
    rows = {}
    for line in log.read_text(encoding='utf-8').splitlines():
        match = re.search(r'(UART_ENVELOPE|SPI_ENVELOPE|I2C_ENVELOPE|ENVELOPE_MIXED) (\{)', line)
        if not match:
            continue
        lane = MARKERS[match.group(1)]
        row, _ = json.JSONDecoder().raw_decode(line[match.start(2):])
        name = key(lane, row, config)
        assert name not in rows, ('duplicate receipt', name)
        assert simulator.lower() in row['backend'].lower(), ('wrong backend', row['backend'])
        if config != 'model' and lane == 'mixed':
            c = MATRIX['native']['configs'][config]
            assert row['config_requested'] == [c['extra'], c['fence']], row
        if config != 'model' and lane == 'i2c':
            c = MATRIX['native']['configs'][config]
            assert f'fence={c["fence"]}:extra={c["extra"]}' in row['backend'], row
        rows[name] = row
    wanted = expected(config)
    assert set(rows) == wanted, ('missing', sorted(wanted - rows.keys()), 'extra', sorted(rows.keys() - wanted))
    tests = ET.parse(xml).findall('.//testcase')
    count = MATRIX['model']['xml_tests'] if config == 'model' else MATRIX['native']['configs'][config]['xml_tests']
    assert len(tests) == count, ('test count', len(tests), count)
    assert not any(t.find(tag) is not None for t in tests for tag in ('error', 'failure', 'skipped')), 'nonpassing XML'
    return {'config': config, 'simulator': simulator, 'tests': count, 'rows': rows}


def semantic(name, row):
    lane = name.split('/')[0]
    if lane == 'uart':
        return [row[k] for k in ('classification', 'observed', 'observed_recovery',
                                  'flags_after_probe', 'flags_after_recovery')]
    if lane == 'spi':
        def frame(f):
            return [f['classification'], f['check'], f['sample_miso_bits'], f['sampled_miso_oe'],
                    [[t, d >> 15 if t == 2 else d] for t, d in f['host_tokens']], f['flags']]
        return [frame(row['probe']), frame(row['recovery'])]
    if lane == 'i2c':
        return [row['status'], row['observed_log'], row['observed_edges'],
                bool(row['stale_first_address_samples']), row['pad_faults']]
    return [row['offered'], row['rejected'], [t for _, t in row['accepted']],
            [t for _, t in row['delivered']], row['i2c_log'], row['i2c_bus_edges']]


def compare(directory):
    collected = {}
    for file in directory.rglob('receipt.json'):
        receipt = json.loads(file.read_text(encoding='utf-8'))
        k = receipt['simulator'], receipt['config']
        assert k not in collected, ('duplicate run', k)
        collected[k] = receipt['rows']
    required = {('tripsim', 'model')} | {(s, c) for s in MATRIX['native']['simulators']
                                         for c in MATRIX['native']['configs']}
    assert collected.keys() == required, ('missing/extra runs', required - collected.keys(), collected.keys() - required)
    native_differences, model_differences = [], []
    for config in MATRIX['native']['configs']:
        a, b = (collected[s, config] for s in MATRIX['native']['simulators'])
        for name in sorted(a):
            if semantic(name, a[name]) != semantic(name, b[name]):
                native_differences.append({'config': config, 'case': name, 'icarus': semantic(name, a[name]),
                                           'verilator': semantic(name, b[name])})
    model = collected['tripsim', 'model']
    for name, row in collected['icarus', 'default'].items():
        candidates = [name + '/cadence1', name + '/cadence2'] if name.startswith(('uart/', 'spi/')) else [name]
        for candidate in candidates:
            if semantic(name, row) != semantic(candidate, model[candidate]):
                model_differences.append({'case': candidate, 'icarus': semantic(name, row),
                                          'tripsim': semantic(candidate, model[candidate])})
    return {'native_differences': native_differences, 'model_service_or_cadence_differences': model_differences,
            'native_rows_compared': sum(len(collected['icarus', c]) for c in MATRIX['native']['configs']),
            'model_note': 'Different service premises: discrepancies require review; no equivalence or physical claim.'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    c = sub.add_parser('collect')
    c.add_argument('--log', type=Path, required=True)
    c.add_argument('--xml', type=Path, required=True)
    c.add_argument('--config', choices=['model', *MATRIX['native']['configs']], required=True)
    c.add_argument('--simulator', choices=['tripsim', *MATRIX['native']['simulators']], required=True)
    c.add_argument('--output', type=Path, required=True)
    d = sub.add_parser('compare')
    d.add_argument('--directory', type=Path, required=True)
    d.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    result = collect(args.log, args.xml, args.config, args.simulator) if args.action == 'collect' else compare(args.directory)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    if args.action == 'compare':
        assert not result['native_differences'], 'native differential mismatch; see comparison receipt'
    print(f'Protocol envelope {args.action}: {args.output}')


if __name__ == '__main__':
    main()
