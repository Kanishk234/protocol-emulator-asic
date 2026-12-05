"""Reconcile compiler and formal endpoints without claiming missing composition."""
import ast
import json
from pathlib import Path
import re
import sys

from phase4_coverage import ROOT, sha

sys.path.insert(0, str(ROOT / 'tools'))
from tripc.compiler import compile_file
from tripc.response import analyze_queries
from tripc.linked_budget import compose_linked_response


def window_coverage(rx_publication, token_delivery, command_window):
    if any(type(x) is not int or x < 0 for x in (rx_publication, token_delivery, command_window)):
        raise ValueError('Clock bounds must be nonnegative integers')
    required = rx_publication + token_delivery
    return dict(required_command_availability_clocks=required,
                proved_command_window_clocks=command_window,
                covered=command_window >= required)


def reconcile_query(query, native):
    if query.get('pin_to_pin_bound') or query.get('deadlock_certificate'):
        raise ValueError('Query unexpectedly claims a full protocol bound')
    if query['status'] != 'bounded' or query['bound_clocks'] != native['bound_clocks']:
        raise ValueError('Isolated compiler/native bounds differ')
    if any(query_case['status'] != 'bounded' for query_case in query['cases']):
        raise ValueError('Unproved compiler query case')
    if (native['safety']['status'] != 'PASS' or native['reachable']['status'] != 'PASS'
            or native['wrong_response']['status'] != 'FAIL'
            or not native['wrong_response']['witnesses_sha256']):
        raise ValueError('Incomplete native proof or fault control')
    return dict(bound_clocks=query['bound_clocks'], compiler_cases=len(query['cases']),
                compiler_assumptions=query['assumptions'],
                endpoint='Specified token visible at eligible EVAL to response-token visibility',
                caveat='Formal reset/prefix states are a subset of compiler-enumerated initial flags. '
                       'Matching numbers do not prove wire entry, queues, selection or memory progress.')


def sources(receipt):
    for name, digest in receipt['source_sha256'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Stale prerequisite: ' + name)


def main():
    inputs = ['programs/i2c_target_eeprom_guard.trw', 'programs/uart.trw',
              'programs/uart_even_parity.trw', 'programs/spi_target.trw',
              'spec/tripwire.yaml', 'tools/tripwire_spec.py',
              'programs/analysis/i2c_memory_response.json',
              'programs/analysis/i2c_memory_linked_budget.json',
              'scripts/ci/phase4_compiler_premises.py']
    for package in ['tripc', 'tripsim']:
        inputs += sorted(str(p.relative_to(ROOT)) for p in (ROOT / 'tools' / package).rglob('*.py'))
    before = {name: sha(ROOT / name) for name in inputs}
    image, _ = compile_file(ROOT / 'programs/i2c_target_eeprom_guard.trw')
    queries = json.loads((ROOT / 'programs/analysis/i2c_memory_response.json').read_text())
    budget = json.loads((ROOT / 'programs/analysis/i2c_memory_linked_budget.json').read_text())
    compiler = analyze_queries(image, queries)
    paths = dict(isolated=ROOT / 'docs/reports/phase4_protocol_service.json',
                 prefix=ROOT / 'build/formal_i2c_prefix_composition/result.json',
                 ack=ROOT / 'build/formal_i2c_ack_command_window/result.json')
    receipts = {name: json.loads(path.read_text()) for name, path in paths.items()}
    prerequisite_hashes = {name: sha(path) for name, path in paths.items()}
    for receipt in receipts.values():
        sources(receipt)
    result = {}
    for name, native in [('address_ack', 'i2c_address'), ('write_ack', 'i2c_write')]:
        result[name] = reconcile_query(compiler[name], receipts['isolated']['results'][native])
        linked = compose_linked_response(image, compiler[name], budget)
        if linked['entry_premises_proven'] or linked['unconditional_pin_bound']:
            raise ValueError('Compiler budget unexpectedly claims full composition')
        result[name]['isolated_linked_budget'] = linked
    # Read the actual proved native snapshot, not a duplicated delivery constant.
    snapshot = ROOT / 'build/formal_i2c_prefix_composition/guard-safety/src/service.sv'
    limits = re.findall(r'assert\(age<(\d+)\)', snapshot.read_text())
    if len(limits) != 1:
        raise ValueError('Review changed first-ACK timing assertion')
    delivery = int(limits[0])
    prefix = receipts['prefix']['results']
    for case in ['memory', 'guard']:
        if any(prefix[case][task]['status'] != 'PASS' for task in ['safety', 'reachable']):
            raise ValueError('Prefix premise is unproved')
    for name in ['no_dequeue', 'memory_emits', 'missing_guard']:
        if prefix[name]['status'] != 'FAIL' or not prefix[name]['witnesses_sha256']:
            raise ValueError('Prefix fault witness is missing')
    ack = receipts['ack']
    for name in ['fast_at_20ns', 'fast_plus_at_20ns']:
        row = ack['results'][name]
        if row['profile'] != budget['profiles'][name] or any(row[t]['status'] != 'PASS' for t in ['safety', 'reachable']):
            raise ValueError('ACK proof differs from original timing gates')
    if ack['suppress_ack']['status'] != 'FAIL' or not ack['suppress_ack']['witnesses_sha256']:
        raise ValueError('ACK fault control is missing')
    module = ast.parse((ROOT / 'scripts/formal_i2c_ack_hold.py').read_text())
    original = next(ast.literal_eval(node.value) for node in module.body
                    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'HARNESS' for t in node.targets))
    old_limits = re.findall(r'assume\(command_delay<=(\d+)\)', original)
    if len(old_limits) != 1:
        raise ValueError('Review changed original ACK command premise')
    rx_publication = result['address_ack']['isolated_linked_budget']['pipeline_clocks']['rx_publish']
    old = window_coverage(rx_publication, delivery, int(old_limits[0]))
    wider = window_coverage(rx_publication, delivery, ack['max_command_availability_clocks'])
    if not wider['covered']:
        raise ValueError('ACK proof window still does not cover conservative delivery')
    result.update(first_ack_delivery_bound_clocks=delivery,
                  assumed_wire_to_rx_publication_clocks=rx_publication,
                  original_ack_window=old, wider_ack_window=wider,
                  native_wire_rx_composed=False, later_transaction_memory_composed=False,
                  source_sha256=before, prerequisite_sha256=prerequisite_hashes,
                  native_snapshot_sha256=sha(snapshot), phase4_gate_complete=False)
    if before != {name: sha(ROOT / name) for name in inputs}:
        raise ValueError('Audit sources changed')
    if prerequisite_hashes != {name: sha(path) for name, path in paths.items()}:
        raise ValueError('Audit prerequisites changed')
    for receipt in receipts.values():
        sources(receipt)
    output = ROOT / 'build/phase4-compiler-premise-audit.json'
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('Isolated bounds agree; conservative first-ACK command window covered. Native wire RX and later memory remain open.')


if __name__ == '__main__':
    main()
