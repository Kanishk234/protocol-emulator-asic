"""Reject incomplete solver evidence even when summary/status files say PASS."""
import pytest
import phase4_uart_spi_source_audit as audit
from phase4_coverage import sha


@pytest.mark.parametrize('status,body,engine,error',[
    ('PASS','ERROR: solver failed\n','abc pdr','Incomplete legacy solver result'),
    ('PASS','DONE (PASS, rc=0)\n','abc pdr','No actual PDR success'),
    ('FAIL','DONE (FAIL, rc=2)\n','smtbmc z3','Missing semantic failure VCD')])
def test_status_file_and_summary_alone_do_not_qualify_solver_evidence(tmp_path,monkeypatch,status,body,engine,error):
    source=tmp_path/'source';source.mkdir();(source/'native.v').write_text('native input')
    actual=tmp_path/'actual';actual.mkdir();(actual/'src').mkdir();(actual/'src/native.v').write_text('native input')
    config='[engines]\n'+engine+'\n[script]\n[files]\nnative.v\n'
    (actual/'config.sby').write_text(config);(actual/'status').write_text(status)
    actual.with_suffix('.log').write_text(body)
    record=dict(status=status,engine=engine,log_sha256=sha(actual.with_suffix('.log')),witnesses_sha256={})
    monkeypatch.setattr(audit,'dump_config',lambda *args:config)
    with pytest.raises(ValueError,match=error):audit.task(source,'proof.sby','safety',actual,record)
