"""Classify structural zero-toggle points without removing unresolved counters."""
import json
import re
from collections import Counter
from pathlib import Path

from phase4_coverage import ROOT, sha


def classify(filename, signal):
    """Only exact, reviewed structural identities earn a classification."""
    if filename == 'trw_alu.v' and signal == 'emask[0]':
        return 'constant_mask_lsb'
    match = re.fullmatch(r'port_status_words\[(\d+)\]', signal)
    if filename == 'trw_host.v' and match and int(match[1]) % 16 >= 10:
        return 'constant_status_padding'
    if filename == 'trw_pins.v':
        match = re.fullmatch(r'(pad_out|pad_oe)\[(\d+)\]', signal)
        if match and int(match[2]) in (3, 6):
            return 'reserved_host_pad'
        match = re.fullmatch(r'own\[(\d+)\]', signal)
        if match and int(match[1]) // 3 in (3, 6):
            return 'reserved_host_owner'
        if signal == 'bad_drive':
            return 'ownership_invariant'
    return 'unresolved'


def inventory(text, root=ROOT):
    counts = Counter()
    unresolved = Counter()
    points = []
    seen = set()
    for row in text.splitlines():
        if not row.startswith("C '"):
            continue
        key, value = row[3:].rsplit("' ", 1)
        meta = dict(p.split('\x02', 1) for p in key.split('\x01') if p)
        if meta.get('t') != 'toggle':
            continue
        hits = int(value)
        if hits < 0:
            raise ValueError('Negative toggle count')
        path = Path(meta['f']).resolve()
        if not path.is_relative_to(root / 'src'):
            continue
        identity = tuple(sorted(meta.items()))
        if identity in seen:
            raise ValueError('Duplicate native point')
        seen.add(identity)
        signal, direction = meta['o'].rsplit(':', 1)
        if direction not in ('0->1', '1->0'):
            raise ValueError('Unknown toggle direction')
        if hits:
            continue
        reason = classify(path.name, signal)
        counts[reason] += 1
        if reason == 'unresolved':
            unresolved[str(path.relative_to(root))] += 1
        points.append(dict(source=str(path.relative_to(root)), metadata=meta,
                           classification=reason))
    if not seen:
        raise ValueError('No project toggle counters')
    return dict(zero_directions=len(points), classifications=dict(counts),
                unresolved_by_file=dict(sorted(unresolved.items())), points=points)


def main():
    folder = ROOT / 'build/phase4-coverage'
    manifest = json.loads((folder / 'combined-report.json').read_text())
    for name, digest in manifest['source_sha256'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Coverage source changed: ' + name)
    # Bind rules to the exact source expressions reviewed below.
    anchors = {
        'src/trw_alu.v': ["wire [15:0] emask = 16'hFFFF >> (4'd15 - f[7:4]);"],
        'src/trw_host.v': ["= {6'd0, port_state[10*status_port +: 10]};"],
        'src/trw_pins.v': ["HOSTPAD = 16'h0048", "own <= {16{3'd7}};",
                          'else if (own_we && !HOSTPAD[own_waddr])',
                          "pad_out = 16'd0;", "pad_oe  = 16'd0;",
                          '`TRW_ASSERT(!bad_drive,'],
    }
    for name, patterns in anchors.items():
        text = (ROOT / name).read_text()
        if any(text.count(pattern) != 1 for pattern in patterns):
            raise ValueError('Review changed classification source: ' + name)
    runs = {}
    for name in manifest['test_runs']:
        path = folder / (name + '.dat')
        if sha(path) != manifest['artifact_sha256'][name + '.dat']:
            raise ValueError('Changed raw coverage: ' + name)
        row = inventory(path.read_text())
        (folder / (name + '-zero-points.json')).write_text(json.dumps(row, indent=2) + '\n')
        runs[name] = {k: v for k, v in row.items() if k != 'points'}
        assert sum(row['classifications'].values()) == row['zero_directions']
    result = dict(scope='Structural classifications of existing zero counters. '
                  'No counter is removed or credited as exercised. All other points '
                  'remain unresolved; hierarchy collapse and initialization limits remain.',
                  runs=runs, source_sha256=manifest['source_sha256'],
                  collector_sha256=sha(__file__),
                  raw_sha256={name + '.dat': manifest['artifact_sha256'][name + '.dat']
                              for name in runs}, phase4_gate_complete=False)
    (folder / 'toggle-gap-classification.json').write_text(json.dumps(result, indent=2) + '\n')
    for name, row in runs.items():
        print(name, row['zero_directions'], row['classifications'])


if __name__ == '__main__':
    main()
