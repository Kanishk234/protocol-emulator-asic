#!/usr/bin/env python3
"""Summarize the source-bound local 55-case Verilator coverage baseline.

LCOV/XML/raw coverage stay in build/. This is line coverage of instrumented
project RTL, not functional coverage, toggle closure or automatic gate closure.
"""
import argparse
import ast
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
MODULES = ['test_chip', 'test_l3', 'test_rot', 'test_phase3', 'test_ack_path',
           'test_spi_flash', 'test_onewire_overdrive', 'test_ps2_framing',
           'test_uart_bridge', 'test_capture_replay', 'test_metamorphic_tap',
           'test_metamorphic_loop', 'test_metamorphic_perm', 'test_metamorphic_timing']
BLOCKS = {
    'pin-full': ('pin', ['test_pin_tx', 'test_pin_rx', 'test_pin_full', 'test_pin_bs',
                        'test_pin_bs_frame', 'test_pin_bs_tx', 'test_pin_bs_b3']),
    'pin-lean': ('pin', ['test_pin_tx', 'test_pin_rx', 'test_pin_full', 'test_pin_bs',
                        'test_pin_bs_frame', 'test_pin_bs_tx', 'test_pin_bs_b3']),
    'host': ('host', ['test_host']),
    'lane': ('lane', ['test_lane', 'test_response_contracts']),
    'pins': ('pins', ['test_pins']),
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def basic_block_database(text):
    """Keep executable block/branch spans; never turn toggles into source lines.

The native LCOV writer expands each retained counter's S source-span metadata.
Filtering is by counter type, independent of hit count, source or hierarchy.
"""
    rows = text.splitlines()
    if not rows or rows[0] != '# SystemC::Coverage-3':
        raise ValueError('Review unknown Verilator coverage format')
    output = [rows[0]]
    for row in rows[1:]:
        if not row:
            continue
        if not row.startswith("C '"):
            raise ValueError('Malformed Verilator coverage row')
        key, hits = row[3:].rsplit("' ", 1)
        metadata = dict(field.split('\x02', 1) for field in key.split('\x01') if field)
        if int(hits) < 0 or metadata.get('t') not in {'line', 'branch', 'toggle', 'expr'}:
            raise ValueError('Review invalid or unknown coverage counter type')
        if metadata['t'] in {'line', 'branch'}:
            output.append(row)
    if len(output) == 1:
        raise ValueError('No executable basic-block coverage counters')
    return '\n'.join(output)+'\n'


def line_records(text, root=ROOT):
    """Merge repeated instance/file records by source line, never by percentage."""
    result = {}
    current = None
    seen = set()
    for row in text.splitlines():
        if row.startswith('SF:'):
            path = Path(row[3:])
            path = (path if path.is_absolute() else root / path).resolve()
            current = str(path.relative_to(root)) if path.is_relative_to(root / 'src') else None
            seen = set()
        elif row.startswith('DA:') and current is not None:
            fields = row[3:].split(',')
            line, count = int(fields[0]), int(fields[1])
            if line <= 0 or count < 0 or line in seen:
                raise ValueError('Invalid or repeated LCOV source line')
            seen.add(line)
            lines = result.setdefault(current, {})
            lines[line] = lines.get(line, 0) + count
        elif row == 'end_of_record':
            current = None
    if not result:
        raise ValueError('No instrumented project RTL line records')
    return result


def case_inventory(directory, modules):
    expected = set()
    for module in modules:
        tree = ast.parse((directory / (module+'.py')).read_text())
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
                isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                and isinstance(d.func.value, ast.Name) and d.func.value.id == 'cocotb'
                and d.func.attr == 'test' for d in node.decorator_list):
                params = []
                for decorator in node.decorator_list:
                    if (isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute)
                            and isinstance(decorator.func.value, ast.Name)
                            and decorator.func.value.id == 'cocotb' and decorator.func.attr == 'parametrize'):
                        if decorator.args:
                            raise ValueError('Review positional parameterization inventory')
                        for keyword in decorator.keywords:
                            values = ast.literal_eval(keyword.value)
                            if (keyword.arg is None or not isinstance(values, (list, tuple)) or not values
                                    or any(type(v) not in (int, str) for v in values)):
                                raise ValueError('Review unsupported parameterization inventory')
                            params.append((keyword.arg, values))
                for values in itertools.product(*(values for _, values in params)):
                    suffix = ''.join('/'+key+'='+str(value) for (key, _), value in zip(params, values))
                    expected.add((module, node.name+suffix))
    return expected


def expected_cases(root=ROOT):
    expected = case_inventory(root / 'test_internal/chip', MODULES)
    if len(expected) != 55:
        raise ValueError('Review changed baseline test inventory')
    return expected


def validate_xml(path, expected):
    cases = ET.parse(path).getroot().findall('.//testcase')
    actual = [(c.get('classname'), c.get('name')) for c in cases]
    if not expected or len(actual) != len(set(actual)) or set(actual) != expected:
        raise ValueError('Missing, duplicate or unexpected test cases')
    if any(c.find(tag) is not None for c in cases for tag in ['failure', 'error', 'skipped']):
        raise ValueError('Coverage regression contains failures/errors/skips')
    return len(cases)


def report(folder, blocks=False):
    manifest = json.loads((folder / 'inputs.json').read_text())
    inputs = manifest['input_sha256']
    if not inputs:
        raise ValueError('Empty coverage source manifest')
    for name, digest in inputs.items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or sha(path) != digest:
            raise ValueError('Coverage inputs changed: ' + name)
    runs = {'chip': validate_xml(folder / 'chip.xml', expected_cases())}
    revisions = {manifest['source_revision']}
    if blocks:
        more = json.loads((folder/'blocks-inputs.json').read_text())
        revisions.add(more['source_revision'])
        if not more['input_sha256']:
            raise ValueError('Empty block source manifest')
        for name, digest in more['input_sha256'].items():
            path = (ROOT / name).resolve()
            if not path.is_relative_to(ROOT) or sha(path) != digest or inputs.get(name, digest) != digest:
                raise ValueError('Block coverage inputs differ: ' + name)
            inputs[name] = digest
        for name, (directory, modules) in BLOCKS.items():
            runs[name] = validate_xml(folder/(name+'.xml'),
                case_inventory(ROOT/'test_internal'/directory, modules))
    # --coverage enables multiple counter types. The unfiltered LCOV export
    # merges them into DA records, so it is not a line-only denominator.
    databases = []
    for name in runs:
        filtered = folder/(name+'.blocks.dat')
        filtered.write_text(basic_block_database((folder/(name+'.dat')).read_text()))
        databases.append(str(filtered))
    label = 'combined' if blocks else 'chip'
    subprocess.run(['verilator_coverage', '--write-info', str(folder/(label+'.info')),
                    *databases], check=True)
    lines = line_records((folder / (label+'.info')).read_text())
    per_file = {}
    for name, counts in sorted(lines.items()):
        if name not in inputs:
            raise ValueError('Unbound instrumented RTL: ' + name)
        if max(counts) > len((ROOT / name).read_text().splitlines()):
            raise ValueError('LCOV line exceeds current source')
        per_file[name] = dict(lines=len(counts), covered=sum(n > 0 for n in counts.values()))
    total = sum(r['lines'] for r in per_file.values())
    covered = sum(r['covered'] for r in per_file.values())
    result = dict(scope=('Full-chip and component runs' if blocks else '55-case full-chip baseline')+
                       '; src/ RTL source spans of native '
                       'line/branch basic-block counters, excluding toggle/expr counters. '
                       'No functional coverage or toggle acceptance claim; gaps need review.',
        source_revisions=sorted(revisions), source_sha256=inputs, collector_sha256=sha(__file__),
        test_runs=runs, tests=sum(runs.values()), failures=0, skips=0, line_total=total, line_covered=covered,
        line_percent=100*covered/total, instrumented_line_target_met=covered/total >= .95,
        per_file=per_file,
        source_files_without_line_records=sorted(str(p.relative_to(ROOT))
            for p in (ROOT/'src').glob('*.v') if str(p.relative_to(ROOT)) not in lines),
        artifact_sha256={name+ext: sha(folder/(name+ext)) for name in runs
                         for ext in ['.dat', '.blocks.dat', '.xml', '.log']},
        lcov_sha256=sha(folder/(label+'.info')),
        phase4_gate_complete=False)
    (folder/(label+'-report.json')).write_text(json.dumps(result, indent=2)+'\n')
    print(f"{label}: {sum(runs.values())} pass; project lines {covered}/{total} ({100*covered/total:.2f}%)")
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder', type=Path, default=ROOT/'build/phase4-coverage')
    parser.add_argument('--blocks', action='store_true', help='Require and merge all five component runs')
    args = parser.parse_args()
    report(args.folder, blocks=args.blocks)
