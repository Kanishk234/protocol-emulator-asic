"""Fixture retries may replace only the named failures, with every case retained."""
import copy
import xml.etree.ElementTree as ET
import pytest
from phase4_capture_retry_review import CAPTURES, combine_results, merge_databases


def cases():
    first={key:ET.Element('testcase',classname=key[0],name=key[1]) for key in CAPTURES|{('other','passing')}}
    retry={key:copy.deepcopy(first[key]) for key in CAPTURES}
    for key in CAPTURES:ET.SubElement(first[key],'failure')
    return first,retry


def test_complete_retry_preserves_all_cases_and_original_failures():
    first,retry=cases();suite=combine_results(first,retry,set(first))
    assert len(suite.findall('testcase'))==4
    assert not suite.findall('.//failure')
    assert all(first[key].find('failure') is not None for key in CAPTURES)


@pytest.mark.parametrize('fault',['missing_original','missing_retry','extra_retry','extra_failure','missing_failure','retry_failure','skip','error'])
def test_unreviewed_failure_or_incomplete_inventory_rejects(fault):
    first,retry=cases();expected=set(first);capture=next(iter(CAPTURES))
    if fault=='missing_original':del first[capture]
    if fault=='missing_retry':del retry[capture]
    if fault=='extra_retry':retry[('other','passing')]=copy.deepcopy(first[('other','passing')])
    if fault=='extra_failure':ET.SubElement(first[('other','passing')],'failure')
    if fault=='missing_failure':first[capture].remove(first[capture].find('failure'))
    if fault=='retry_failure':ET.SubElement(retry[capture],'failure')
    if fault in ['skip','error']:ET.SubElement(first[('other','passing')],'skipped' if fault=='skip' else 'error')
    with pytest.raises(ValueError):combine_results(first,retry,expected)


HEADER='# SystemC::Coverage-3\n'
ROW="C '\x01f\x02src/x.v\x01t\x02toggle\x01o\x02x:0->1' "


def test_counter_merge_keeps_exact_native_inventory_and_sum():
    assert merge_databases(HEADER+ROW+'0\n',HEADER+ROW+'7\n')==HEADER+ROW+'7\n'
    assert merge_databases(HEADER+ROW+'3\n',HEADER+ROW+'7\n')==HEADER+ROW+'10\n'


@pytest.mark.parametrize('changed',[HEADER,HEADER+ROW+'-1\n',HEADER+ROW+'1\n'+ROW+'2\n',HEADER+ROW.replace('x:','y:')+'1\n'])
def test_bad_counter_inventory_rejects(changed):
    with pytest.raises(ValueError):merge_databases(HEADER+ROW+'1\n',changed)
