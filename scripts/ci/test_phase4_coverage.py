"""Checks against inflated or malformed project line-coverage summaries."""
import pytest

from phase4_coverage import basic_block_database, case_inventory, expected_cases, line_records, validate_xml


def test_parameterized_inventory_requires_each_variant(tmp_path):
    (tmp_path/'test_fixture.py').write_text('@cocotb.test()\n'
        '@cocotb.parametrize(edge=["rise", "fall"])\n'
        'async def test_edges(dut, edge): pass\n')
    expected = case_inventory(tmp_path, ['test_fixture'])
    assert expected == {('test_fixture', 'test_edges/edge=rise'),
                        ('test_fixture', 'test_edges/edge=fall')}
    xml = tmp_path/'results.xml'
    xml.write_text('<testsuite><testcase classname="test_fixture" name="test_edges/edge=rise"/></testsuite>')
    with pytest.raises(ValueError):
        validate_xml(xml, expected)


@pytest.mark.parametrize('body', [
    '<testcase classname="m" name="a"/>',
    '<testcase classname="m" name="a"/><testcase classname="m" name="a"/>',
    '<testcase classname="m" name="a"><failure/></testcase><testcase classname="m" name="b"/>',
    '<testcase classname="m" name="a"><skipped/></testcase><testcase classname="m" name="b"/>',
    '<testcase classname="m" name="a"><error/></testcase><testcase classname="m" name="b"/>',
])
def test_rejects_incomplete_failed_or_skipped_runs(body, tmp_path):
    path = tmp_path/'results.xml'
    path.write_text('<testsuites><testsuite>'+body+'</testsuite></testsuites>')
    with pytest.raises(ValueError):
        validate_xml(path, {('m', 'a'), ('m', 'b')})


def test_accepts_complete_xml_inventory(tmp_path):
    path = tmp_path/'results.xml'
    path.write_text('<testsuites><testsuite><testcase classname="m" name="a"/>'
                    '<testcase classname="m" name="b"/></testsuite></testsuites>')
    assert validate_xml(path, {('m', 'a'), ('m', 'b')}) == 2


def test_toggle_hits_cannot_cover_an_unexecuted_basic_block():
    header = '# SystemC::Coverage-3\n'
    line = "C '\x01f\x02src/trw_lane.v\x01l\x0210\x01t\x02line\x01S\x0210-12' 0\n"
    branch = "C '\x01f\x02src/trw_lane.v\x01l\x0220\x01t\x02branch\x01S\x0220-22' 2\n"
    toggle = "C '\x01f\x02src/trw_lane.v\x01l\x0210\x01t\x02toggle' 9999\n"
    expression = "C '\x01f\x02src/trw_lane.v\x01l\x0210\x01t\x02expr' 9999\n"
    assert basic_block_database(header+line+branch+toggle+expression) == header+line+branch


def test_rejects_unknown_counter_type():
    with pytest.raises(ValueError, match='unknown coverage counter'):
        basic_block_database("# SystemC::Coverage-3\nC '\x01t\x02new_type' 100\n")


def test_merges_instance_records_and_excludes_vendor(tmp_path):
    root = tmp_path.resolve()
    text = ('SF:src/trw_lane.v\nDA:10,0\nDA:20,0\nend_of_record\n'
            'SF:src/trw_lane.v\nDA:10,8\nend_of_record\n'
            'SF:vendor/model.v\nDA:1,9999\nend_of_record\n')
    assert line_records(text, root) == {'src/trw_lane.v': {10: 8, 20: 0}}


@pytest.mark.parametrize('records', ['DA:0,1', 'DA:1,-1', 'DA:1,0\nDA:1,9'])
def test_rejects_malformed_lines(records, tmp_path):
    with pytest.raises(ValueError):
        line_records('SF:src/trw_lane.v\n'+records+'\nend_of_record', tmp_path.resolve())


def test_rejects_vendor_only_or_empty_coverage(tmp_path):
    with pytest.raises(ValueError, match='No instrumented'):
        line_records('SF:vendor/model.v\nDA:1,100\nend_of_record', tmp_path.resolve())


def test_current_baseline_inventory():
    cases = expected_cases()
    assert len(cases) == 55
    assert ('test_l3', 'test_l3_uart_rx_framing') in cases
    assert ('test_ack_path', 'test_ack_entry_path') in cases
