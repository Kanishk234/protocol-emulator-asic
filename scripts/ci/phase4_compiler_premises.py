"""Reconcile compiler and formal endpoints without claiming missing composition."""
import ast
import argparse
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


def reconcile_wire_rx(receipt, required_clocks, safety_config, cover_config):
    if (type(required_clocks) is not int or required_clocks < 0
            or receipt['observer_publication_clocks'] != required_clocks):
        raise ValueError('Wire RX and compiler publication bounds differ')
    if ('mode prove' not in safety_config or 'TRW_RX_FIXED_WITNESS' in safety_config
            or 'mode cover' not in cover_config or '-DTRW_RX_FIXED_WITNESS' not in cover_config):
        raise ValueError('Fixed witness must not restrict safety')
    proofs = receipt['proofs']
    if (proofs['safety']['status'] != 'PASS' or proofs['safety']['engine'] != 'abc pdr'
            or proofs['reachable']['status'] != 'PASS'
            or len(proofs['reachable']['cover_steps']) != 2
            or len(proofs['reachable']['witnesses_sha256']) != 2):
        raise ValueError('Incomplete native wire RX safety or covers')
    controls = receipt['mutation_controls']
    if set(controls) != {'wrong_order', 'lose_ack_framing', 'corrupt_publication'} or any(
            row['status'] != 'FAIL' or not row['witnesses_sha256'] for row in controls.values()):
        raise ValueError('Missing wire RX fault counterexample')
    return dict(observer_publication_clocks=required_clocks,
                compiler_publication_number_matches=True,
                caveat='Receive-only, selected, immediately drained, no TX commands/restart. '
                       'Does not establish guard selection, TX-controlled framing/echo or later memory composition.')


def reconcile_ack_rx(receipt, required_clocks, safety_config, cover_config):
    if (receipt['command_window_clocks'] != [3, required_clocks]
            or not receipt['unbounded_induction_pass']
            or not receipt['native_functional_text_unchanged']):
        raise ValueError('ACK/RX window or native-induction qualification differs')
    if ('mode prove' not in safety_config or 'TRW_RX_FIXED_WITNESS' in safety_config
            or 'mode cover' not in cover_config or '-DTRW_RX_FIXED_WITNESS' not in cover_config):
        raise ValueError('ACK/RX witness must not restrict safety')
    proofs = receipt['proofs']
    if (proofs['safety']['status'] != 'PASS' or proofs['safety']['engine'] != 'smtbmc z3'
            or proofs['reachable']['status'] != 'PASS'
            or len(proofs['reachable']['witnesses_sha256']) != 2):
        raise ValueError('Incomplete ACK/RX proof or covers')
    controls = receipt['mutation_controls']
    if set(controls) != {'publish_own_ack', 'suppress_ack'} or any(
            row['status'] != 'FAIL' or not row['witnesses_sha256'] for row in controls.values()):
        raise ValueError('Missing ACK/RX fault counterexample')
    return dict(command_window_clocks=[3, required_clocks], native_tx_rx_interaction_proved=True,
                caveat='Continuously selected and immediately drained, two bytes and responses. '
                       'Guard selection and actual lane/fabric/memory delivery remain separate.')


def reconcile_advance_read(proof, review, proof_hash):
    if review.get('proof_receipt_sha256') != proof_hash or review.get('source_sha256') != proof.get('source_sha256'):
        raise ValueError('Native advance-read review is not bound to proof')
    if (set(proof['proofs']) != {'safety','reachable'} or
            proof['proofs']['safety']['status'] != 'PASS' or
            proof['proofs']['safety']['engine'] != 'abc pdr' or
            proof['proofs']['reachable']['status'] != 'PASS' or
            len(proof['proofs']['reachable']['witnesses_sha256']) != 2):
        raise ValueError('Incomplete native advance-read theorem')
    controls=proof['mutation_controls']
    if set(controls) != {'bad_return','bad_increment'} or any(
            r['status'] != 'FAIL' or not r['witnesses_sha256'] for r in controls.values()):
        raise ValueError('Missing native advance-read fault witnesses')
    covers=review['covers']
    if set(covers) != set(proof['proofs']['reachable']['witnesses_sha256']) or {r['released'] for r in covers.values()} != {False,True}:
        raise ValueError('Missing reviewed native advance-read covers')
    from phase4_i2c_advance_read import READS
    for r in covers.values():
        if (r.get('reads') != [list(pair) for pair in READS] or r.get('pointer') != 1 or
                r.get('cache') != 255 or r.get('state') != 'M_WAIT' or
                r.get('routine_returned') is not True or r.get('one_clock_returns') is not True or
                r.get('grant_spacing') != 4):
            raise ValueError('Wrong reviewed native advance-read endpoint')
    return dict(native_l1_first_cache_advance_proved=True,
        caveat='Cold supplied-input/release component, one-clock read-only SRAM and four-clock grants. '
               'Does not prove fabric delivery, wire ACK/NACK, later transactions or memory composition.')


def main(component_root=None):
    component_root=Path(component_root or ROOT/'build').resolve()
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
                 prefix=component_root / 'formal_i2c_prefix_composition/result.json',
                 ack=component_root / 'formal_i2c_ack_command_window/result.json',
                 wire_rx=component_root / 'formal_i2c_wire_rx/result.json',
                 ack_rx=component_root / 'formal_i2c_ack_rx/result.json',
                 advance_read=ROOT / 'build/formal_i2c_advance_read/result.json',
                 advance_review=ROOT / 'build/formal_i2c_advance_read/review.json')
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
    snapshot = component_root / 'formal_i2c_prefix_composition/guard-safety/src/service.sv'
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
    wire_snapshots = {name: component_root / ('formal_i2c_wire_rx/' + name + '/config.sby')
                      for name in ['safety', 'reachable']}
    wire_lemma = reconcile_wire_rx(receipts['wire_rx'], rx_publication,
                                  wire_snapshots['safety'].read_text(), wire_snapshots['reachable'].read_text())
    old = window_coverage(rx_publication, delivery, int(old_limits[0]))
    wider = window_coverage(rx_publication, delivery, ack['max_command_availability_clocks'])
    if not wider['covered']:
        raise ValueError('ACK proof window still does not cover conservative delivery')
    ack_rx_snapshots = {name: component_root / ('formal_i2c_ack_rx/' + name + '/config.sby')
                        for name in ['safety', 'reachable']}
    ack_rx_lemma = reconcile_ack_rx(receipts['ack_rx'], wider['required_command_availability_clocks'],
                                  ack_rx_snapshots['safety'].read_text(), ack_rx_snapshots['reachable'].read_text())
    if receipts['advance_review']['reviewer_sha256'] != sha(ROOT/'scripts/ci/phase4_i2c_advance_read.py'):
        raise ValueError('Changed native advance-read reviewer')
    advance_lemma = reconcile_advance_read(receipts['advance_read'], receipts['advance_review'], prerequisite_hashes['advance_read'])
    result.update(first_ack_delivery_bound_clocks=delivery,
                  assumed_wire_to_rx_publication_clocks=rx_publication,
                  original_ack_window=old, wider_ack_window=wider,
                  native_wire_rx_composed=False, later_transaction_memory_composed=False,
                  wire_rx_receive_only_lemma=wire_lemma,
                  wire_rx_config_sha256={name: sha(path) for name, path in wire_snapshots.items()},
                  native_ack_rx_lemma=ack_rx_lemma,
                  native_l1_advance_read_lemma=advance_lemma,
                  ack_rx_config_sha256={name: sha(path) for name, path in ack_rx_snapshots.items()},
                  source_sha256=before, prerequisite_sha256=prerequisite_hashes,
                  component_evidence_root=str(component_root),
                  native_snapshot_sha256=sha(snapshot), phase4_gate_complete=False)
    if before != {name: sha(ROOT / name) for name in inputs}:
        raise ValueError('Audit sources changed')
    if prerequisite_hashes != {name: sha(path) for name, path in paths.items()}:
        raise ValueError('Audit prerequisites changed')
    for receipt in receipts.values():
        sources(receipt)
    output = ROOT / 'build/phase4-compiler-premise-audit.json'
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('Isolated bounds, RX publication and native ACK/RX interaction agree. Guard/fabric delivery and later memory composition remain open.')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--component-root',type=Path,
        help='Directory containing source-bound native prerequisite artifacts (default: build)')
    main(parser.parse_args().component_root)
