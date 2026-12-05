import copy
import pytest
from phase4_uart_acceptance import validate_records,validate_xml


def fixture():
    ok={'status':'PASS'};bad={'status':'FAIL','witnesses_sha256':{'trace.vcd':'a'*64}}
    sources={p:'a'*64 for p in ['src/trw_pin_rx.v','src/trw_lane.v','src/trw_fabric.v',
        'programs/uart.trw','test_internal/chip/test_uart_acceptance.py']}
    service=dict(pin_registers=['0000']*22,minimum_boot_for_arrival=3,
        results=dict(safety=ok,reachable=ok,wrong_accept_mask=bad),source_sha256=sources)
    cadence=dict(pin_registers=service['pin_registers'],quiet_reset_clocks=3,
        result=ok,mutation_control=bad,source_sha256=sources)
    comp=dict(prerequisites=dict(service=dict(results=service['results']),
        cadence=dict(result=ok,mutation_control=bad),rx_contract=dict(safety=ok,reachable=ok)),
        source_sha256=sources)
    wire=dict(pin_registers=service['pin_registers'],frames=256,framing_errors=4,
        host_drain_checks=256,native_status=0,sigrok_bytes=256,
        minimum_completion_spacing=4340,source_sha256=sources)
    return {name:copy.deepcopy(row) for name,row in
            dict(composition=comp,service=service,cadence=cadence,wire=wire).items()}


def test_complete_chain_accepts():
    assert validate_records(**fixture())


@pytest.mark.parametrize('field,value',[('frames',255),('host_drain_checks',255),
    ('native_status',1),('sigrok_bytes',0),('minimum_completion_spacing',8)])
def test_incomplete_wire_evidence_rejected(field,value):
    records=fixture();records['wire'][field]=value
    with pytest.raises(ValueError):validate_records(**records)


def test_weaker_startup_lemma_rejected():
    records=fixture();records['cadence']['quiet_reset_clocks']=2
    with pytest.raises(ValueError):validate_records(**records)


def test_different_pin_image_rejected():
    records=fixture();records['wire']['pin_registers']=['0001']*22
    with pytest.raises(ValueError):validate_records(**records)


def test_concrete_negative_witness_required():
    records=fixture();records['service']['results']['wrong_accept_mask']['witnesses_sha256']={}
    with pytest.raises(ValueError):validate_records(**records)


def test_different_source_binding_rejected():
    records=fixture();records['wire']['source_sha256']['src/trw_lane.v']='b'*64
    with pytest.raises(ValueError):validate_records(**records)


def test_skipped_wire_case_rejected(tmp_path):
    p=tmp_path/'result.xml';p.write_text('<testsuite><testcase name="test_default_uart_all_bytes_back_to_back"><skipped/></testcase></testsuite>')
    with pytest.raises(ValueError):validate_xml(p)
