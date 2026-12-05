import copy
import hashlib

import pytest

import phase4_component_coverage_review as reviewer
from phase4_component_coverage_review import check_baseline_annotation, check_sources, check_xml, contextual_reason, review


def point(signal, source='src/trw_host.v', hierarchy='tb_host.u_host',
          page='v_toggle/trw_host__N2_NB4_NC9'):
    return tuple(sorted(dict(f=source, h=hierarchy, page=page, o=signal + ':0->1',
                             t='toggle', l='1', n='1').items()))


def pin(signal):
    return point(signal, 'src/trw_pins.v', 'tb_host.u_pins', 'v_toggle/trw_pins__N4')


def test_partition_keeps_denominator_and_unresolved_points():
    identities = [point('port_status_words[10]'), pin('a_out[0]'), point('irq_st[4]'),
                  point('port_status_word[10]'), point('irq_en[0]'), point('unknown[0]')]
    baseline = dict.fromkeys(identities, 0)
    baseline[point('already_observed[0]')] = 5
    directed = dict(baseline)
    directed[identities[4]] = 2
    row = review('host', baseline, {'new': directed})
    assert row['native_direction_points'] == 7
    assert row['baseline_zero_directions'] == sum(row['classifications'].values()) == 6
    assert row['classifications'] == dict(structural_or_invariant=1, fixture_constant=1,
        parameter_constant=1, guarded_padding=1, observed_in_directed=1, unresolved=1)
    assert row['raw_still_zero'] == 5
    assert not row['baseline_zero_review_complete']


def test_initialization_hit_is_not_relabelled_as_functional_exercise():
    identity = pin('pin_a[0]')
    row = review('host', {identity: 0}, {'new': {identity: 1}})
    assert row['raw_previously_zero_with_new_hits'] == 1
    assert row['classifications'] == {'fixture_constant': 1}


@pytest.mark.parametrize('field,value', [('h', 'tb_host.*'), ('h', 'other.u_pins'),
    ('page', 'v_toggle/trw_pins'), ('page', 'v_toggle/trw_pins__N6'), ('f', 'src/vendor/trw_pins.v')])
def test_fixture_reason_cannot_transfer_to_other_hierarchy_or_parameters(field, value):
    meta = dict(pin('a_out[0]'))
    meta[field] = value
    assert contextual_reason('host', meta) == 'unresolved'
    assert contextual_reason('pins', dict(pin('a_out[0]'))) == 'unresolved'


def test_fixture_bounds_and_live_irq_bits_remain_unclassified():
    for signal in ['a_out[4]', 'pin_a[20]', 'pad_oe[16]', 'own[0]']:
        assert contextual_reason('host', dict(pin(signal))) == 'unresolved'
    for bit in range(11):
        reason = contextual_reason('host', dict(point(f'irq_st[{bit}]')))
        assert (reason == 'parameter_constant') == (4 <= bit < 8)
    for bit in range(16):
        reason = contextual_reason('host', dict(point(f'port_status_word[{bit}]')))
        assert (reason == 'guarded_padding') == (bit >= 10)


def test_inventory_changes_and_collapsed_instances_are_rejected():
    a, b = point('a'), point('b')
    with pytest.raises(ValueError, match='inventories'):
        review('host', {a: 0}, {'new': {b: 1}})
    meta = dict(a)
    meta['h'] = 'tb_host.*'
    collapsed = tuple(sorted(meta.items()))
    with pytest.raises(ValueError, match='Collapsed'):
        review('host', {collapsed: 0}, {'new': {collapsed: 1}})
    with pytest.raises(ValueError, match='component'):
        review('chip', {a: 0}, {'new': {a: 1}})
    with pytest.raises(ValueError, match='directed'):
        review('host', {a: 0}, {})


def test_shared_component_dependencies_are_checked_without_relabelling_history(tmp_path, monkeypatch):
    monkeypatch.setattr(reviewer, 'ROOT', tmp_path)
    source = tmp_path / 'src/a.v'
    source.parent.mkdir()
    source.write_text('native unchanged\n')
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    baseline = {'src/a.v': digest, 'programs/old.trw': 'historical'}
    receipt = {'source_sha256': {'src/a.v': digest}}
    assert check_sources(baseline, receipt, ['src/a.v']) == receipt['source_sha256']
    changed = copy.deepcopy(receipt)
    changed['source_sha256']['src/a.v'] = 'different'
    with pytest.raises(ValueError, match='differs'):
        check_sources(baseline, changed, ['src/a.v'])
    source.write_text('native changed\n')
    with pytest.raises(ValueError, match='changed'):
        check_sources(baseline, receipt, ['src/a.v'])


@pytest.mark.parametrize('outcome', ['', '<failure/>', '<error/>', '<skipped/>'])
def test_directed_xml_requires_exact_case_and_success(tmp_path, outcome):
    path = tmp_path / 'results.xml'
    path.write_text('<testsuite><testcase classname="host" name="case">' + outcome + '</testcase></testsuite>')
    if outcome:
        with pytest.raises(ValueError, match='Incomplete'):
            check_xml(path, {('host', 'case')})
    else:
        check_xml(path, {('host', 'case')})
        with pytest.raises(ValueError, match='Incomplete'):
            check_xml(path, {('host', 'different')})


def test_only_documented_local_evidence_annotation_may_differ():
    raw = dict(source_sha256={'src/a.v': 'native'}, artifact_sha256={'host.dat': 'raw'}, passed=1)
    annotated = dict(raw, evidence_kind='local Verilator run, 2026-12-04; not CI')
    check_baseline_annotation(raw, annotated)
    for key, value in [('source_sha256', {}), ('artifact_sha256', {}), ('passed', 2),
                       ('evidence_kind', 'CI acceptance')]:
        changed = dict(annotated)
        changed[key] = value
        with pytest.raises(ValueError, match='annotation'):
            check_baseline_annotation(raw, changed)
