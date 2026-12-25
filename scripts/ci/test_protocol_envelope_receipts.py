"""The CI receipt gate must reject omitted, duplicated and nonpassing rows."""
import json

import pytest

from protocol_envelope_receipts import collect, expected, semantic


def test_frozen_roster_sizes():
    assert {c: len(expected(c)) for c in ('model', 'default', 'p6', 'split')} == {
        'model': 77, 'default': 45, 'p6': 4, 'split': 4,
    }


@pytest.mark.parametrize('mutation', ['none', 'missing', 'duplicate', 'backend', 'skip', 'fail'])
def test_receipt_gate(tmp_path, mutation):
    rows = [f'I2C_ENVELOPE {json.dumps({"case": name.split("/")[1], "backend": "Icarus Verilog:fence=0:extra=-1"})}'
            for name in sorted(expected('p6'))]
    if mutation == 'missing':
        rows.pop()
    elif mutation == 'duplicate':
        rows.append(rows[0])
    elif mutation == 'backend':
        rows[0] = rows[0].replace('Icarus Verilog', 'Verilator')
    log, xml = tmp_path / 'run.log', tmp_path / 'results.xml'
    log.write_text('\n'.join(rows), encoding='utf-8')
    child = '<skipped/>' if mutation == 'skip' else '<failure/>' if mutation == 'fail' else ''
    xml.write_text(f'<testsuite><testcase>{child}</testcase><testcase/></testsuite>', encoding='utf-8')
    if mutation == 'none':
        assert len(collect(log, xml, 'p6', 'icarus')['rows']) == 4
    else:
        with pytest.raises(AssertionError):
            collect(log, xml, 'p6', 'icarus')


def test_spi_event_timestamp_normalization_preserves_event_direction():
    def receipt(time, direction):
        f = dict(classification='PASS', check={}, sample_miso_bits=[1], sampled_miso_oe=[1],
                 host_tokens=[[2, time | direction << 15], [0, 0xA5]], flags=[0, 0])
        return dict(probe=f, recovery=f)
    assert semantic('spi/example', receipt(100, 1)) == semantic('spi/example', receipt(101, 1))
    assert semantic('spi/example', receipt(100, 1)) != semantic('spi/example', receipt(100, 0))
