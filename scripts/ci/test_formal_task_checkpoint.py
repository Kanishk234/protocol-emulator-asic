"""Never resume a stale/incomplete formal stage or mismatching native inputs."""
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_task_checkpoint import recover,snapshot_manifest

CFG='[options]\nmode prove\ndepth 32\n[engines]\nsmtbmc z3\n[script]\nprep -top top\n[files]\nservice.sv\nrom.hex\n'


def fixture(tmp_path,expect='PASS'):
    native=tmp_path/'native';native.mkdir();job=tmp_path/'safety';(job/'src').mkdir(parents=True)
    for name,text in [('service.sv','module top; endmodule\n'),('rom.hex','00ff\n')]:
        (native/name).write_text(text);(job/'src'/name).write_text(text)
    (job/'config.sby').write_text(CFG)
    rc=0 if expect=='PASS' else 2
    (job/'status').write_text(f'{expect} {rc} 5\n')
    log='successful proof by k-induction.\nElapsed clock time [H:MM:SS (secs)]: 0:00:05 (5)\n'+f'DONE ({expect}, rc={rc})\n'
    job.with_suffix('.log').write_text(log)
    if expect=='FAIL':(job/'trace.vcd').write_text('actual synthetic test waveform\n')
    return native,job


def test_complete_inductive_task_reuses_exact_inputs(tmp_path):
    native,job=fixture(tmp_path);r=recover(CFG,native,job,'PASS','smtbmc z3',True)
    assert r['status']=='PASS' and r['evidence_reused'] and r['seconds']==5
    assert set(r['generated_inputs_sha256'])=={'service.sv','rom.hex'}


@pytest.mark.parametrize('fault',['rtl','rom','config','status','exit','missing_done','missing_induction','interrupted','error_after','snapshot_missing','missing_time'])
def test_false_saved_pass_is_rejected(tmp_path,fault):
    native,job=fixture(tmp_path);log=job.with_suffix('.log')
    if fault=='rtl':(native/'service.sv').write_text('changed native source')
    elif fault=='rom':(job/'src/rom.hex').write_text('0000')
    elif fault=='config':(job/'config.sby').write_text(CFG.replace('depth 32','depth 1'))
    elif fault=='status':(job/'status').write_text('ERROR 16 5')
    elif fault=='exit':(job/'status').write_text('PASS 16 5')
    elif fault=='missing_done':log.write_text(log.read_text().split('DONE')[0])
    elif fault=='missing_induction':log.write_text(log.read_text().replace('successful proof by k-induction.','basecase pass'))
    elif fault=='interrupted':log.write_text('Keyboard interrupt\n'+log.read_text())
    elif fault=='error_after':log.write_text(log.read_text()+'ERROR engine failed\n')
    elif fault=='snapshot_missing':(job/'src/rom.hex').unlink()
    else:log.write_text('successful proof by k-induction.\nDONE (PASS, rc=0)\n')
    with pytest.raises((ValueError,FileNotFoundError)):recover(CFG,native,job,'PASS','smtbmc z3',True)


def test_wrong_engine_rejected(tmp_path):
    native,job=fixture(tmp_path)
    with pytest.raises(ValueError,match='engine'):recover(CFG,native,job,'PASS','different',True)


def test_saved_fail_requires_real_waveform(tmp_path):
    native,job=fixture(tmp_path,'FAIL');(job/'trace.vcd').unlink()
    with pytest.raises(ValueError,match='witness'):recover(CFG,native,job,'FAIL','smtbmc z3')


def test_completed_fail_with_normal_footer(tmp_path):
    native,job=fixture(tmp_path,'FAIL');log=job.with_suffix('.log')
    log.write_text(log.read_text()+"SBY 00:00:01 The following tasks failed: ['safety']\n")
    assert recover(CFG,native,job,'FAIL','smtbmc z3')['status']=='FAIL'


@pytest.mark.parametrize('declaration',['../escape.sv','/tmp/escape.sv','one two three','service.sv\nservice.sv'])
def test_bad_snapshot_declarations_rejected(tmp_path,declaration):
    cfg='[files]\n'+declaration+'\n'
    with pytest.raises((ValueError,FileNotFoundError)):snapshot_manifest(cfg,tmp_path)
