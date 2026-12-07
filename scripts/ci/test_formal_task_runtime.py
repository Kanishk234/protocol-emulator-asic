"""Runtime changes must retain proof acceptance and stop timed-out solver trees."""
import json
from pathlib import Path
import sys
import textwrap
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_task_runtime import run_task


def fake_sby(tmp_path,body):
    p=tmp_path/'fake_sby'
    p.write_text('#!'+sys.executable+'\n'+textwrap.dedent('''
        import pathlib,sys
        out=pathlib.Path(sys.argv[sys.argv.index('-d')+1]);out.mkdir(parents=True,exist_ok=True)
    ''')+textwrap.dedent(body))
    p.chmod(0o755)
    return p


def invoke(tmp_path,body,**kwargs):
    return run_task('unused.sby',tmp_path,'safety',tmp_path/'job','PASS','smtbmc z3',
        sby_executable=fake_sby(tmp_path,body),**kwargs)


def test_induction_marker_and_explicit_budget_are_retained(tmp_path):
    r=invoke(tmp_path,"(out/'status').write_text('PASS')\nprint('successful proof by k-induction.')\n",
        timeout_seconds=13,require_induction=True)
    assert r['status']=='PASS' and r['timeout_seconds']==13


def test_pass_without_induction_is_rejected(tmp_path):
    with pytest.raises(RuntimeError,match='No unbounded induction'):
        invoke(tmp_path,"(out/'status').write_text('PASS')\n",require_induction=True)


@pytest.mark.parametrize('status,code',[('ERROR',1),('UNKNOWN',0),('PASS',1),('FAIL',2)])
def test_incomplete_or_failed_results_never_become_passes(tmp_path,status,code):
    with pytest.raises(RuntimeError,match='expected PASS'):
        invoke(tmp_path,f"(out/'status').write_text({status!r})\nsys.exit({code})\n")


def test_missing_status_cannot_reuse_stale_pass(tmp_path):
    p=tmp_path/'job';p.mkdir();(p/'status').write_text('PASS')
    with pytest.raises(RuntimeError,match='MISSING'):invoke(tmp_path,'pass\n')


def test_fail_requires_actual_waveform(tmp_path):
    tool=fake_sby(tmp_path,"(out/'status').write_text('FAIL')\nsys.exit(2)\n")
    with pytest.raises(RuntimeError,match='no actual counterexample'):
        run_task('x',tmp_path,'safety',tmp_path/'job','FAIL','smtbmc z3',sby_executable=tool)


@pytest.mark.parametrize('budget',[0,-1,True,None])
def test_invalid_budgets_are_rejected(tmp_path,budget):
    with pytest.raises(ValueError):invoke(tmp_path,'pass\n',timeout_seconds=budget)


def test_timeout_stops_parent_and_child_and_records_nonacceptance(tmp_path):
    tool=fake_sby(tmp_path,'''
        import subprocess,signal,time
        child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'])
        (out/'child.pid').write_text(str(child.pid))
        def stop(*unused):
            child.terminate();child.wait();sys.exit(1)
        signal.signal(signal.SIGTERM,stop)
        time.sleep(60)
    ''')
    with pytest.raises(RuntimeError,match='TIMEOUT'):
        run_task('x',tmp_path,'safety',tmp_path/'job','PASS','smtbmc z3',timeout_seconds=0.5,sby_executable=tool)
    data=json.loads((tmp_path/'job.timeout.json').read_text())
    assert data['status']=='TIMEOUT' and data['accepted'] is False
    pid=int((tmp_path/'job/child.pid').read_text())
    stat=Path(f'/proc/{pid}/stat')
    assert not stat.exists() or stat.read_text().split()[2]=='Z'
