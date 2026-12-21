"""Reconcile native wire proof receipts with the declared compiler clock windows."""

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / 'docs/reports'
BUDGET = ROOT / 'programs/analysis/i2c_memory_linked_budget.json'
FAULT = REPORTS / 'phase4_i2c_write_wire_fault.json'
CLOCKS = {
    'fast': (65, 60, 5, 'fast_at_20ns'),
    'fast-plus': (37, 13, 3, 'fast_plus_at_20ns'),
    'fast-plus-even': (25, 25, 3, 'fast_plus_at_20ns'),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_receipt(path):
    receipt = json.loads(path.read_text())
    for source, expected in receipt['source_sha256'].items():
        if digest(ROOT / source) != expected:
            raise ValueError(f'{path.name}: stale source {source}')
    return receipt


def main():
    budget = json.loads(BUDGET.read_text())['profiles']
    patterns = ('recovery_wire_*', 'recovery_symbolic_*', 'write_wire_*',
                'readback_wire_*', 'read_continue_wire_*', 'partial_write_wire_*',
                'read_reply_service_*', 'readback_guard_delivery', 'partial_read_stop_*',
                'warm_read_stop', 'read_reply_pause_offsets',
                'read_reply_response_wire_closure', 'read_reply_payload_wire_closure',
                'read_reply_read_wire_closure', 'read_reply_read-from-ack_wire_closure',
                'read_reply_after-start_wire_closure')
    paths = sorted({path for pattern in patterns for path in
                    REPORTS.glob(f'phase4_i2c_{pattern}.json')})
    rows = []
    recovery = set()
    partial_write = set()
    partial_read = set()
    for path in paths:
        if path == FAULT:
            continue
        receipt = checked_receipt(path)
        if receipt['proof']['status'] != 'PASS':
            raise ValueError(f'{path.name}: expected a completed proof')
        names = [name for name, clocks in CLOCKS.items()
                 if receipt.get('profile') in (name, clocks[3])
                 and receipt.get('low_clocks', clocks[0]) == clocks[0]]
        if len(names) != 1:
            raise ValueError(f'{path.name}: ambiguous profile {names}')
        profile = names[0]
        low, high, setup, key = CLOCKS[profile]
        if any(receipt.get(name, value) != value for name, value in
               (('low_clocks', low), ('high_clocks', high), ('setup_clocks', setup))):
            raise ValueError(f'{path.name}: incorrect profile metadata')
        window = budget[key]
        if (high < window['response_edge_min'] or low < window['sample_edge_min']
                or setup != window['required_setup']):
            raise ValueError(f'{path.name}: compiler clock premise mismatch')
        if path.name.startswith(('phase4_i2c_recovery_symbolic_', 'phase4_i2c_partial_write_wire_')):
            delimiter, prefix = receipt['delimiter'], receipt['prefix_bits']
            case = (profile, delimiter, prefix)
            cases = recovery if path.name.startswith('phase4_i2c_recovery_symbolic_') else partial_write
            if delimiter not in ('stop', 'restart') or prefix not in range(1, 8) or case in cases:
                raise ValueError(f'{path.name}: invalid or duplicate recovery partition')
            cases.add(case)
        if path.name.startswith('phase4_i2c_partial_read_stop_'):
            prefix = receipt['prefix_bits']
            if prefix not in range(1, 8) or (profile, prefix) in partial_read:
                raise ValueError(f'{path.name}: invalid or duplicate read partition')
            partial_read.add((profile, prefix))
        rows.append(dict(receipt=str(path.relative_to(ROOT)), sha256=digest(path),
                         profile=profile, low_clocks=low, high_clocks=high,
                         setup_clocks=setup, compiler_profile=key))
    if not rows:
        raise ValueError('No wire proof receipts found')
    fault = checked_receipt(FAULT)['proof']
    if fault['status'] != 'FAIL' or not fault['witnesses_sha256']:
        raise ValueError('Lost-ACK fault control did not produce its expected counterexample')
    component_rows = []
    for name, engine, expected_covers in (
        ('wire_address_prefix', 'abc pdr', 2),
        ('wire_guard_release', 'abc pdr', 1),
        ('wire_two_read_bytes', 'conservative bit-parallel AIG evaluation', 2),
    ):
        path = REPORTS / f'phase4_i2c_{name}.json'
        receipt = checked_receipt(path)
        proofs = receipt['proofs']
        safety, cover = proofs['safety'], proofs['reachable']
        if (safety['status'] != 'PASS' or safety['engine'] != engine
                or cover['status'] != 'PASS'
                or len(cover['cover_steps']) != expected_covers
                or len(cover['witnesses_sha256']) != expected_covers):
            raise ValueError(f'{path.name}: missing unbounded safety or reachability evidence')
        if name == 'wire_two_read_bytes':
            fault = receipt['mutation_controls']['corrupted_reply']
            if (safety['assignments'] != 65536 or safety['properties'] != 17
                    or fault['status'] != 'EXPECTED_VIOLATION'
                    or fault['model_sha256'] == safety['model_sha256']):
                raise ValueError(f'{path.name}: missing full enumeration or corrupted-reply control')
        component_rows.append(dict(receipt=str(path.relative_to(ROOT)), sha256=digest(path)))
    offer_rows = []
    for low, high, setup, key in CLOCKS.values():
        path = REPORTS / f'phase4_i2c_wire_native_offer_{low}_{high}.json'
        receipt = checked_receipt(path)
        if (receipt['status'] != 'PASS' or receipt['quotient']['status'] != 'PASS'
                or receipt['assignments'] != 512 or receipt['properties'] != 41
                or receipt['offer_edge_bound'] != 12
                or (receipt['low_clocks'], receipt['high_clocks'], receipt['setup_clocks'])
                != (low, high, setup)):
            raise ValueError(f'{path.name}: incomplete native offer contract')
        window = budget[key]
        if (12 >= high or high < window['response_edge_min']
                or low < window['sample_edge_min'] or setup != window['required_setup']):
            raise ValueError(f'{path.name}: native offer or compiler clock window mismatch')
        offer_rows.append(dict(receipt=str(path.relative_to(ROOT)), sha256=digest(path),
                               offer_edge_bound=12, compiler_profile=key))
    expected_recovery = {(profile, delimiter, prefix) for profile in CLOCKS
                         for delimiter in ('stop', 'restart') for prefix in range(1, 8)}
    print(json.dumps(dict(
        compiler_budget_sha256=digest(BUDGET), checked_receipts=rows,
        checked_component_receipts=component_rows,
        checked_native_offer_receipts=offer_rows,
        fault_receipt_sha256=digest(FAULT),
        completed_recovery_partitions=len(recovery),
        missing_recovery_partitions=sorted(expected_recovery - recovery),
        completed_partial_write_partitions=len(partial_write),
        missing_partial_write_partitions=sorted(expected_recovery - partial_write),
        completed_partial_read_stop_partitions=len(partial_read),
        missing_partial_read_stop_partitions=sorted(
            {(profile, prefix) for profile in CLOCKS for prefix in range(1, 8)} - partial_read),
        phase4_gate_complete=False,
        scope='Source hashes and clock-window consistency for bounded proof receipts. '
              'General firmware service delivery and transaction composition remain open.',
    ), indent=2))


if __name__ == '__main__':
    main()
