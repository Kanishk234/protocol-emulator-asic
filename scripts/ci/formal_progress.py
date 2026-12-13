"""Read-only live formal progress/resource telemetry; never affects proof status."""
from contextlib import contextmanager
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import threading
import time


def tail(path,lines=3):
    try:
        with Path(path).open('rb') as stream:
            stream.seek(0,2);length=stream.tell();stream.seek(max(0,length-4096))
            return stream.read().decode(errors='replace').splitlines()[-lines:]
    except OSError:return []


def resources(proc=Path('/proc'),pid=None):
    pid=os.getpid() if pid is None else pid
    memory={}
    try:
        for line in (proc/'meminfo').read_text().splitlines():
            key,value=line.split(':',1)
            if key in ['MemTotal','MemAvailable','SwapFree']:memory[key+'_kB']=int(value.split()[0])
    except (OSError,ValueError):pass
    rows={}
    for folder in proc.glob('[0-9]*'):
        try:
            fields={k:v.strip() for k,v in (line.split(':',1) for line in (folder/'status').read_text().splitlines() if ':' in line)}
            rows[int(folder.name)]=dict(pid=int(folder.name),parent=int(fields['PPid']),name=fields['Name'],rss_kB=int(fields.get('VmRSS','0 kB').split()[0]))
        except (OSError,KeyError,ValueError):continue
    owned={pid};changed=True
    while changed:
        expanded=owned|{p for p,row in rows.items() if row['parent'] in owned}
        changed=expanded!=owned;owned=expanded
    children=[row for p,row in rows.items() if p in owned]
    children.sort(key=lambda row:row['rss_kB'],reverse=True)
    return dict(memory=memory,process_count=len(children),largest_owned_processes=children[:5])


@contextmanager
def monitor(folder,interval=60):
    folder=Path(folder);stop=threading.Event();begin=time.monotonic()
    def emit():
        while not stop.is_set():
            try:
                paths=['safety.log','safety/engine_0/logfile_basecase.txt','safety/engine_0/logfile_induction.txt']
                row=dict(utc=datetime.now(timezone.utc).isoformat(),elapsed_seconds=round(time.monotonic()-begin),
                    resources=resources(),progress={n:tail(folder/n) for n in paths})
                print('FORMAL_PROGRESS '+json.dumps(row),flush=True)
            except Exception as error:
                # Telemetry is diagnostic; it can neither accept nor reject a theorem.
                print('FORMAL_PROGRESS_UNAVAILABLE '+type(error).__name__,flush=True)
            if stop.wait(interval):break
    thread=threading.Thread(target=emit,name='formal-progress',daemon=True);thread.start()
    try:yield
    finally:stop.set();thread.join(timeout=2)
