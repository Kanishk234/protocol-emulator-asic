import copy

import pytest

from phase4_compiler_premises import reconcile_ack_rx, reconcile_query, reconcile_wire_rx, window_coverage


def test_original_eight_clock_window_is_insufficient():
    assert window_coverage(3, 6, 8) == dict(required_command_availability_clocks=9,
        proved_command_window_clocks=8, covered=False)
    assert window_coverage(3, 6, 9)['covered']


@pytest.mark.parametrize('value', [-1, True, 1.5])
def test_invalid_clock_bounds_are_rejected(value):
    with pytest.raises(ValueError):
        window_coverage(value, 6, 9)


def fixture():
    query = dict(status='bounded', bound_clocks=4, cases=[dict(status='bounded')], assumptions=['entry is supplied'])
    native = dict(bound_clocks=4, safety=dict(status='PASS'), reachable=dict(status='PASS'),
                  wrong_response=dict(status='FAIL', witnesses_sha256={'trace.vcd': 'witness'}))
    return query, native


def test_equal_numbers_preserve_premise_caveat():
    query, native = fixture()
    row = reconcile_query(query, native)
    assert row['bound_clocks'] == 4
    assert 'subset' in row['caveat']


def test_protocol_claim_cannot_be_inferred_from_lane_bound():
    query, native = fixture()
    query['pin_to_pin_bound'] = True
    with pytest.raises(ValueError, match='protocol'):
        reconcile_query(query, native)


def test_mismatched_bound_and_missing_fault_witness_are_rejected():
    query, native = fixture()
    wrong = copy.deepcopy(native)
    wrong['bound_clocks'] = 5
    with pytest.raises(ValueError, match='bounds'):
        reconcile_query(query, wrong)
    native['wrong_response']['witnesses_sha256'] = {}
    with pytest.raises(ValueError, match='control'):
        reconcile_query(query, native)


def wire_fixture():
    receipt = dict(observer_publication_clocks=3, proofs=dict(
        safety=dict(status='PASS', engine='abc pdr'),
        reachable=dict(status='PASS', cover_steps=[170, 170],
                       witnesses_sha256={'trace0.vcd': 'a', 'trace1.vcd': 'b'})),
        mutation_controls={name: dict(status='FAIL', witnesses_sha256={'trace.vcd': 'c'})
                           for name in ['wrong_order', 'lose_ack_framing', 'corrupt_publication']})
    return receipt, 'mode prove\nread -formal -sv service.sv', 'mode cover\nread -DTRW_RX_FIXED_WITNESS service.sv'


def test_receive_only_bound_keeps_composition_caveat():
    receipt, safety, cover = wire_fixture()
    row = reconcile_wire_rx(receipt, 3, safety, cover)
    assert row['compiler_publication_number_matches']
    assert 'Does not establish guard selection' in row['caveat']


@pytest.mark.parametrize('defect', ['wrong_bound', 'restricted_safety', 'missing_cover',
                                 'missing_control', 'no_counterexample', 'not_proved'])
def test_incomplete_wire_evidence_cannot_supply_publication_bound(defect):
    receipt, safety, cover = wire_fixture()
    if defect == 'wrong_bound': receipt['observer_publication_clocks'] = 2
    if defect == 'restricted_safety': safety += '\n-DTRW_RX_FIXED_WITNESS'
    if defect == 'missing_cover': receipt['proofs']['reachable']['witnesses_sha256'].pop('trace1.vcd')
    if defect == 'missing_control': receipt['mutation_controls'].pop('wrong_order')
    if defect == 'no_counterexample': receipt['mutation_controls']['wrong_order']['witnesses_sha256'] = {}
    if defect == 'not_proved': receipt['proofs']['safety']['status'] = 'UNKNOWN'
    with pytest.raises(ValueError):
        reconcile_wire_rx(receipt, 3, safety, cover)


def ack_rx_fixture():
    receipt, safety, cover = wire_fixture()
    receipt.update(command_window_clocks=[3, 9], unbounded_induction_pass=True,
                   native_functional_text_unchanged=True)
    receipt['proofs']['safety']['engine'] = 'smtbmc z3'
    receipt['mutation_controls'] = {name: dict(status='FAIL', witnesses_sha256={'trace.vcd': 'c'})
                                    for name in ['publish_own_ack', 'suppress_ack']}
    return receipt, safety, cover


def test_combined_ack_rx_window_keeps_delivery_premise():
    receipt, safety, cover = ack_rx_fixture()
    row = reconcile_ack_rx(receipt, 9, safety, cover)
    assert row['native_tx_rx_interaction_proved']
    assert 'delivery remain separate' in row['caveat']


@pytest.mark.parametrize('defect', ['short_window', 'not_inductive', 'changed_logic',
                                 'restricted_safety', 'missing_cover', 'no_counterexample'])
def test_unqualified_combined_ack_rx_cannot_close_delivery_premise(defect):
    receipt, safety, cover = ack_rx_fixture()
    if defect == 'short_window': receipt['command_window_clocks'] = [3, 8]
    if defect == 'not_inductive': receipt['unbounded_induction_pass'] = False
    if defect == 'changed_logic': receipt['native_functional_text_unchanged'] = False
    if defect == 'restricted_safety': safety += '\n-DTRW_RX_FIXED_WITNESS'
    if defect == 'missing_cover': receipt['proofs']['reachable']['witnesses_sha256'].pop('trace1.vcd')
    if defect == 'no_counterexample': receipt['mutation_controls']['publish_own_ack']['witnesses_sha256'] = {}
    with pytest.raises(ValueError):
        reconcile_ack_rx(receipt, 9, safety, cover)
