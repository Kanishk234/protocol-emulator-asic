"""Explicit runtime budgets for long formal tasks; acceptance requirements retained."""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import time


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stop_group(process):
    try:os.killpg(process.pid,signal.SIGTERM)
    except ProcessLookupError:return
    try:process.wait(timeout=5)
    except subprocess.TimeoutExpired:pass
    # Reap the leader and stop any surviving solver in this task's new group.
    try:os.killpg(process.pid,signal.SIGKILL)
    except ProcessLookupError:pass
    process.wait()


def run_task(config,cwd,task,out,expect,engine,timeout_seconds=900,require_induction=False,
             sby_executable='sby'):
    if isinstance(timeout_seconds,bool) or not isinstance(timeout_seconds,(int,float)) or timeout_seconds<=0:
        raise ValueError('Formal timeout must be a positive number of seconds')
    if expect not in ['PASS','FAIL']:raise ValueError('Unsupported expected formal status')
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True)
    log=out.with_suffix('.log');timeout_receipt=out.with_suffix('.timeout.json')
    timeout_receipt.unlink(missing_ok=True)
    (out/'status').unlink(missing_ok=True)
    begin=time.monotonic()
    command=[str(sby_executable),'-f','-d',str(out),str(config),task]
    print(f'{task}: start {engine}; runtime budget {timeout_seconds:g}s; log {log}',flush=True)
    with log.open('w') as stream:
        process=subprocess.Popen(command,cwd=cwd,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            process.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            stop_group(process)
            elapsed=round(time.monotonic()-begin,3)
            timeout_receipt.write_text(json.dumps(dict(status='TIMEOUT',seconds=elapsed,
                timeout_seconds=timeout_seconds,engine=engine,log_sha256=sha(log),
                accepted=False),indent=2)+'\n')
            raise RuntimeError(f'{task}: TIMEOUT after {elapsed}s; no acceptance; see {log}') from None
        except BaseException:
            stop_group(process)
            raise
    status=(out/'status').read_text().split()[0] if (out/'status').exists() else 'MISSING'
    if status!=expect or (expect=='PASS' and process.returncode!=0) or (expect=='FAIL' and process.returncode==0):
        raise RuntimeError(f'{task}: expected {expect}, got {status}/exit{process.returncode}; see {log}')
    text=log.read_text();witnesses=sorted(out.rglob('*.vcd'))
    if expect=='FAIL' and not witnesses:raise RuntimeError('Mutation has no actual counterexample: '+str(log))
    if engine=='abc pdr' and expect=='PASS' and 'Property proved.' not in text:
        raise RuntimeError('No unbounded PDR success: '+str(log))
    if require_induction and expect=='PASS' and 'successful proof by k-induction.' not in text:
        raise RuntimeError('No unbounded induction success: '+str(log))
    record=dict(status=status,seconds=round(time.monotonic()-begin,3),timeout_seconds=timeout_seconds,
        engine=engine,log_sha256=sha(log),
        cover_steps=list(map(int,re.findall(r'reached cover statement .* step (\d+)',text))),
        witnesses_sha256={str(p.relative_to(out)):sha(p) for p in witnesses})
    print(task,expect,record['seconds'],'s',flush=True)
    return record
