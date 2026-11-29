"""Isolated, budgeted two-state combinational equivalence for experimental units.

The native checker is independent of the physical engine. It proves the stated
module only; it does not qualify temporal behavior, four-state semantics or GDS.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import time
from copy import deepcopy

from pdforge.core.evidence import ROOT, digest, inside, load, sha
from pdforge.core.executor import supervise
from pdforge.core.ledger import validate

BWRAP_SHA256 = 'e318903862396f96de3df57264e0158682b952fd3fb53ac23d876413e7b30f71'


def tools():
    bwrap = ROOT / 'pdforge/.local/toolchain/bubblewrap/usr/bin/bwrap'
    suite = Path(os.environ.get('PDFORGE_OSS_CAD_SUITE', str(Path.home() / 'oss-cad-suite'))).resolve()
    yosys = suite / 'bin/yosys'
    if not bwrap.is_file() or sha(bwrap) != BWRAP_SHA256:
        raise ValueError('Pinned local bubblewrap unavailable; use an isolated cloud checker')
    if not yosys.is_file():
        raise ValueError('Optional native Yosys unavailable; use an isolated cloud checker')
    version = subprocess.check_output([str(yosys), '-V'], text=True, timeout=10).strip()
    return {'bwrap': str(bwrap), 'bwrap_sha256': sha(bwrap), 'suite': str(suite),
            'yosys_sha256': sha(yosys), 'yosys_version': version,
            'time_sha256':sha('/usr/bin/time'),'sandbox_adapter_sha256':sha(__file__),'supervisor_sha256':sha(supervise.__code__.co_filename)}


def sandbox_command(scratch, command, tool_receipt, timing_file=None):
    scratch = Path(scratch).resolve()
    if not scratch.is_relative_to(ROOT / 'pdforge/.local'):
        raise ValueError('Native checker scratch must stay isolated')
    if not isinstance(command, list) or not command or command[0] not in ('/tools/bin/yosys', '/usr/bin/python3', '/usr/bin/true', '/usr/bin/iverilog', '/usr/bin/vvp'):
        raise ValueError('Unreviewed native checker executable')
    args = [tool_receipt['bwrap'], '--unshare-all', '--new-session', '--die-with-parent',
            '--cap-drop', 'ALL', '--clearenv', '--ro-bind', '/usr', '/usr',
            '--ro-bind', '/lib', '/lib', '--ro-bind', '/lib64', '/lib64',
            '--ro-bind', tool_receipt['suite'], '/tools', '--bind', str(scratch), '/work',
            '--symlink','usr/bin','/bin','--proc', '/proc', '--dev', '/dev', '--chdir', '/work',
            '--setenv', 'HOME', '/work', '--setenv', 'PATH', '/tools/bin:/usr/bin',
            '--setenv', 'LANG', 'C','--dir','/tmp','--setenv','TMPDIR','/work']
    if timing_file is not None:
        if not re.fullmatch(r'[a-z0-9_-]+\.usage',timing_file):raise ValueError('Invalid timing artifact name')
        command=['/usr/bin/time','-f','%U %S %e %M','-o','/work/'+timing_file,'--']+command
    return args + ['--'] + command


def isolated_run(scratch,command,receipt,label,wall_s,cpu_s):
    timing=label+'.usage'
    result=supervise(sandbox_command(scratch,command,receipt,timing),scratch,wall_s,cpu_s,
        max_log_bytes=1000000,file_limit_bytes=10000000,disk_limit_bytes=100000000,memory_limit_bytes=2000000000)
    result['outer_supervisor_child_cpu_s']=result['cpu_s']
    result['cpu_s']=None
    path=Path(scratch)/timing
    if path.is_file():
        lines=path.read_text().splitlines()
        try:
            user,system,elapsed,rss=map(float,lines[-1].split())
            if min(user,system,elapsed,rss)<0:raise ValueError('Negative meter value')
            result.update(cpu_s=user+system,inner_wall_s=elapsed,peak_rss_bytes=int(rss*1024),
                          cpu_measurement='GNU time inside PID namespace; 0.01-second precision')
        except (ValueError,IndexError):result['cpu_measurement']='unknown: meter output malformed'
    if result['status']=='completed' and result['cpu_s'] is None:
        result['status']='failed';result['reason']='Successful native command lacks inner CPU accounting'
    return result

def proof_script(top):
    if not re.fullmatch('[A-Za-z_][A-Za-z0-9_]*', top):
        raise ValueError('Invalid proof module name')
    commands=[]
    for name in ('golden','candidate'):
        commands += [f'read_verilog {name}.v',f'prep -top {top} -flatten',
                     'memory_map','opt_clean','check -assert',f'write_json {name}.json','design -reset']
    return '; '.join(commands)


def cut_visible_state(data,top,new_name):
    """Reduce equal-state induction to combinational output/next-state equality.
    Supported state is ordinary DFFs whose Q bits are visible unit outputs, with
    a direct top-level clock. Latches, memories, hidden state, resets and changed
    clocking fail closed. No weak temporal-induction assumption is silently added.
    """
    module=deepcopy(data['modules'][top])
    ports=module['ports'];original_ports=deepcopy(ports)
    if any(name.startswith('__pdforge_') for name in ports):raise ValueError('Reserved verification port prefix')
    input_bits={bit:(name,index) for name,port in ports.items() if port['direction']=='input' for index,bit in enumerate(port['bits'])}
    outputs={}
    for name,port in ports.items():
        if port['direction'] not in ('input','output'):raise ValueError('Bidirectional unit ports unsupported')
        if port['direction']=='output':
            for index,bit in enumerate(port['bits']):outputs.setdefault(bit,[]).append((name,index))
    if any('init' in net.get('attributes',{}) for net in module.get('netnames',{}).values()):
        raise ValueError('Explicit state initialization is outside the supported unit contract')
    signature={};remove=[]
    for cell_name,cell in module.get('cells',{}).items():
        kind=cell['type']
        if kind in ('$assume','$assert','$cover','$anyconst','$anyseq','$allconst','$allseq'):
            raise ValueError('Verification assumptions/nondeterminism in candidate are forbidden')
        if kind!='$dff':
            if re.search(r'ff|latch|mem',kind,re.I):raise ValueError('Unsupported sequential primitive: '+kind)
            continue
        connection=cell['connections'];clock=connection.get('CLK',[])
        if len(clock)!=1 or clock[0] not in input_bits:raise ValueError('Clock must be an unchanged direct unit input')
        if len(connection['D'])!=len(connection['Q']):raise ValueError('Malformed register width')
        for d,q in zip(connection['D'],connection['Q']):
            aliases=sorted(outputs.get(q,[]))
            if not aliases:raise ValueError('Hidden state requires a stronger configured equivalence engine')
            name,index=aliases[0]
            key=name+':'+str(index)
            if key in signature:raise ValueError('Ambiguous state correspondence')
            signature[key]={'aliases':aliases,'clock':input_bits[clock[0]],'parameters':cell['parameters']}
            for suffix,direction,bit in [('state','input',q),('next','output',d)]:
                port='__pdforge_'+suffix+'_'+name+'_'+str(index)
                ports[port]={'direction':direction,'bits':[bit]}
                module.setdefault('netnames',{})[port]={'hide_name':0,'bits':[bit],'attributes':{}}
        remove.append(cell_name)
    for name in remove:del module['cells'][name]
    interface={name:{'direction':p['direction'],'width':len(p['bits'])} for name,p in original_ports.items()}
    return {'modules':{new_name:module}},signature,interface


CUT_PROOF='; '.join(['read_json cut-gold.json','read_json cut-gate.json',
    'miter -equiv -flatten gold gate miter','hierarchy -top miter','opt_clean',
    'sat -enable_undef -set-def-inputs -prove trigger 0 -verify -dump_json counterexample.json'])


def prepare(baseline, candidate, top):
    receipt = tools()
    script = proof_script(top)
    inputs = {}
    for label, path in [('baseline', baseline), ('candidate', candidate)]:
        p = Path(path).resolve()
        if not p.is_file() or p.stat().st_size > 1_000_000:
            raise ValueError('Unit source missing or larger than checker limit')
        inputs[label] = {'path': str(p), 'sha256': sha(p)}
    return {'schema': 1, 'top': top, 'inputs': inputs, 'tool_receipt': receipt,
            'script': script, 'checker_sha256': sha(__file__)}


def proposal(job):
    return {'family': 'formal-' + job['top'], 'mechanism': 'independent clock-preserving unit equivalence',
            'expected_effect': 'Prove outputs and next-state functions for arbitrary equal visible state and unit inputs',
            'falsifier': 'Unproven equivalence point, sequential state, tool failure or input mutation',
            'baseline': job['inputs']['baseline']['sha256'],
            'patch_hash': job['inputs']['candidate']['sha256'],
            'config_hash': digest({'top': job['top'], 'script': job['script'], 'checker': job['checker_sha256']}),
            'tool_hash': digest(job['tool_receipt']), 'seed': 0, 'stage': 'formal',
            'checks': ['all output and next-state points proven', 'unchanged clock/state correspondence', 'sandbox isolation'],
            'cost': {'wall_s': 90, 'cpu_s': 90, 'disk_bytes': 100_000_000,
                     'remote_minutes': 0, 'agent_tokens': 0, 'spend_usd': 0, 'full_flows': 0},
            'rollback': 'Retain counterexample/failure log; discard isolated candidate',
            'evidence': [digest(job)]}


def execute(ledger, job):
    if job != prepare(job['inputs']['baseline']['path'], job['inputs']['candidate']['path'], job['top']):
        raise ValueError('Checker job/input/tool provenance changed')
    p = proposal(job)
    fingerprint = validate(p)
    old = next((r for r in ledger.rows() if r['fingerprint'] == fingerprint), None)
    if old:
        if old['state'] == 'completed':
            stored = json.loads(old['result'])
            if sha(stored['log_path']) != stored['log_sha256']:
                raise ValueError('Cached proof log changed')
            return stored
        raise ValueError('Proof already attempted; retain failure and re-diagnose')
    eid = ledger.reserve(p, 'native')
    scratch = ROOT / 'pdforge/.local' / ('proof-' + eid)
    scratch.mkdir(parents=True)
    for label, filename in [('baseline', 'golden.v'), ('candidate', 'candidate.v')]:
        source = job['inputs'][label]
        data = Path(source['path']).read_bytes()
        (scratch / filename).write_bytes(data)
        if sha(scratch / filename) != source['sha256']:
            raise ValueError('Proof source changed during copy')
    ledger.prepare_dispatch(eid, {'job_identity': digest(job), 'scope': 'unit equivalence'})
    ledger.transition(eid, 'running', remote_id='native-proof-' + eid)
    phases=[];started=time.monotonic();cpu=0.;state_signature={}
    try:
        def phase(command):
            remaining=90-(time.monotonic()-started)
            if remaining<=0:raise ValueError('Unit proof total wall budget exhausted')
            result=isolated_run(scratch,['/tools/bin/yosys','-Q','-T','-p',command],job['tool_receipt'],
                'phase-'+str(len(phases)),remaining,max(.001,90-sum((r['cpu_s'] or 0) for r in phases)))
            phases.append(result)
            if result['status']!='completed':raise ValueError('Native verifier phase failed: '+result['status'])
        phase(job['script'])
        gold,sg,ig=cut_visible_state(load(scratch/'golden.json'),job['top'],'gold')
        gate,sc,ic=cut_visible_state(load(scratch/'candidate.json'),job['top'],'gate')
        if sg!=sc or ig!=ic:raise ValueError('Clock/state correspondence or external interface changed')
        state_signature=sg
        (scratch/'cut-gold.json').write_text(json.dumps(gold))
        (scratch/'cut-gate.json').write_text(json.dumps(gate))
        phase(CUT_PROOF)
        run={'status':'completed','phases':phases,'state_signature':state_signature}
    except (ValueError,OSError,KeyError) as error:
        run={'status':'failed','phases':phases,'state_signature':state_signature,'reason':str(error)}
    run.update(wall_s=time.monotonic()-started,cpu_s=sum(r['cpu_s'] for r in phases) if all(r['cpu_s'] is not None for r in phases) else None,
               log='\n'.join(r['log'] for r in phases))
    path=scratch/'proof-result.json';path.write_text(json.dumps(run,indent=2)+'\n')
    unchanged = all(sha(source['path']) == source['sha256'] for source in job['inputs'].values())
    passed = run['status'] == 'completed' and 'SAT proof finished - no model found: SUCCESS!' in run['log'] and unchanged
    result = {'status': 'pass' if passed else 'fail', 'evidence': digest(run),
              'job_identity': digest(job), 'log_path': str(path), 'log_sha256': sha(path),
              'property': 'two-state output and next-state equivalence with unchanged visible-state/clock correspondence', 'top': job['top'],
              'scope': 'stated unit, initially corresponding visible registers; no four-state or chip-wide qualification',
              'state_bits':len(state_signature),
              'tool_receipt': job['tool_receipt'], 'baseline_unchanged': unchanged,
              'physical_qualified': False, 'wall_s': run['wall_s'], 'cpu_s': run['cpu_s']}
    ledger.record_usage(eid, {k:run[k] for k in ('wall_s','cpu_s') if run[k] is not None})
    ledger.transition(eid, 'completed' if passed else 'failed', result=result)
    if ledger.disk_mode()=='concurrent-retained':
        result['resource_release']=ledger.release_executor(eid,result['evidence'],[scratch])
    return result
