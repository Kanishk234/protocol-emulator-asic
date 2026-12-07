"""Resume only completed formal stages with exact config/source snapshots."""
import json
from pathlib import Path
import re
import shlex
import subprocess
import time
from formal_task_runtime import run_task,sha


def dump_config(config,cwd,task):
    return subprocess.check_output(['sby','--dumpcfg',str(config),task],cwd=cwd,text=True).strip()


def snapshot_manifest(config_text,cwd):
    section=None;result={}
    for raw in config_text.splitlines():
        line=raw.strip()
        if line.startswith('['):section=line
        elif section=='[files]' and line and not line.startswith('#'):
            words=shlex.split(line)
            if len(words) not in [1,2]:raise ValueError('Unsupported formal input declaration')
            destination,source=(words[0],words[0]) if len(words)==1 else words
            p=Path(destination)
            if p.is_absolute() or '..' in p.parts or destination in result:raise ValueError('Invalid snapshot destination')
            result[destination]=sha(Path(cwd)/source)
    if not result:raise ValueError('Missing declared formal inputs')
    return result


def recover(config_text,cwd,out,expect,engine,require_induction=False):
    out=Path(out);log=out.with_suffix('.log')
    if (out/'config.sby').read_text().strip()!=config_text.strip():raise ValueError('Saved task configuration differs')
    inputs=snapshot_manifest(config_text,cwd)
    if any(sha(out/'src'/name)!=digest for name,digest in inputs.items()):raise ValueError('Saved formal source differs')
    status=(out/'status').read_text().split()
    text=log.read_text()
    done=list(re.finditer(r'DONE \((PASS|FAIL), rc=(\d+)\)',text))
    if not done or status[0]!=expect or done[-1].group(1)!=expect:raise ValueError('No completed expected task status')
    rc=int(done[-1].group(2))
    if len(status)>1 and int(status[1])!=rc:raise ValueError('Saved status/log exit mismatch')
    tail=text[done[-1].end():].strip()
    if tail and (expect=='PASS' or any('The following tasks failed:' not in row for row in tail.splitlines())):
        raise ValueError('Output after completed task is not a normal footer')
    if (expect=='PASS' and rc!=0) or (expect=='FAIL' and rc==0):raise ValueError('Wrong saved task exit status')
    if 'Keyboard interrupt' in text or 'external termination signal' in text:raise ValueError('Interrupted task is incomplete')
    if require_induction and 'successful proof by k-induction.' not in text:raise ValueError('No saved induction success')
    if engine=='abc pdr' and expect=='PASS' and 'Property proved.' not in text:raise ValueError('No saved PDR success')
    actual_engines=config_text.split('[engines]',1)[1].split('[script]',1)[0].strip()
    if actual_engines!=engine:raise ValueError('Wrong saved formal engine')
    witnesses=sorted(out.rglob('*.vcd'))
    if expect=='FAIL' and not witnesses:raise ValueError('No actual saved fault witness')
    elapsed=re.findall(r'Elapsed clock time.*\((\d+)\)\s*$',text,re.M)
    if not elapsed:raise ValueError('Missing completed task elapsed time')
    return dict(status=expect,engine=engine,seconds=int(elapsed[-1]),elapsed_source='SBY elapsed clock',
        log_sha256=sha(log),cover_steps=list(map(int,re.findall(r'reached cover statement .* step (\d+)',text))),
        witnesses_sha256={str(p.relative_to(out)):sha(p) for p in witnesses},
        evidence_reused=True,generated_inputs_sha256=inputs,
        task_config_sha256=sha(out/'config.sby'),status_sha256=sha(out/'status'))


def run_checkpoint(config,cwd,task,out,expect,engine,timeout_seconds=900,require_induction=False):
    out=Path(out);config_text=dump_config(config,cwd,task)
    checkpoint=out.with_suffix('.checkpoint.json')
    if out.exists():
        try:
            record=recover(config_text,cwd,out,expect,engine,require_induction)
        except (ValueError,FileNotFoundError,IndexError) as error:
            # Preserve this owned incomplete/different experiment before the
            # ordinary fresh runner removes its stale status/work directory.
            archived=out.with_name(out.name+'-previous-'+str(time.time_ns()))
            out.rename(archived)
            for suffix in ['.log','.checkpoint.json','.timeout.json']:
                p=out.with_suffix(suffix)
                if p.exists():p.rename(archived.with_suffix(suffix))
            print(task,'preserved incomplete/different task:',str(error),flush=True)
        else:
            checkpoint.write_text(json.dumps(record,indent=2)+'\n')
            print(task,expect,'reused completed task; exact configuration/input snapshots match',flush=True)
            return record
    before=snapshot_manifest(config_text,cwd)
    record=run_task(config,cwd,task,out,expect,engine,timeout_seconds=timeout_seconds,require_induction=require_induction)
    if before!=snapshot_manifest(config_text,cwd):raise ValueError('Formal inputs changed during task')
    verified=recover(config_text,cwd,out,expect,engine,require_induction)
    record.update(evidence_reused=False,generated_inputs_sha256=verified['generated_inputs_sha256'],
        task_config_sha256=verified['task_config_sha256'],status_sha256=verified['status_sha256'])
    checkpoint.write_text(json.dumps(record,indent=2)+'\n')
    return record
