"""Reject incomplete chip configuration evidence; retain native-group scope."""
import pytest
from phase4_chip_config_coverage import validate_collector
from phase4_host_coverage_delta import compare


def collector():
    return dict(bursts=28,word_writes=616,checks=464,
        unit_stored_bits=[307,119,119,119],unit_rising_bits=[307,119,119,119],
        unit_falling_bits=[307,119,119,119],source_sha256={'rtl.v':'0'*64})


def test_complete_observations():
    validate_collector(collector(),['rtl.v'])


@pytest.mark.parametrize('field',['bursts','word_writes','checks'])
@pytest.mark.parametrize('bad',[0,True,27.0])
def test_partial_or_wrong_type_counts(field,bad):
    data=collector(); data[field]=bad
    with pytest.raises(ValueError): validate_collector(data,['rtl.v'])


@pytest.mark.parametrize('field',['unit_stored_bits','unit_rising_bits','unit_falling_bits'])
@pytest.mark.parametrize('bad',[[307,119,119],[307,119,119,118],[307.0,119,119,119]])
def test_missing_or_partial_banks(field,bad):
    data=collector(); data[field]=bad
    with pytest.raises(ValueError): validate_collector(data,['rtl.v'])


def test_missing_sources():
    with pytest.raises(ValueError): validate_collector(collector(),['rtl.v','host.py'])


def test_native_groups_are_not_expanded_into_instances():
    key=tuple(sorted(dict(f='src/trw_pin_cfg.v',h='chip.g_unit[*]',o='cfg[0]:0->1').items()))
    result=compare({key:0},{key:4})
    assert result['native_direction_points']==1
    assert result['previously_zero_now_observed']==1
