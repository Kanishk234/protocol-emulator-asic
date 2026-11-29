"""Version-pinned physical execution contracts and owned asynchronous GitHub runs.

General designs run only from isolated source copies. Neither this bridge nor its
runner edits production inputs or weakens the official qualification flow.
"""
import base64
import hashlib
import json
from pathlib import Path
import re

from pdforge.core.evidence import ROOT, digest, finite, inside, load, pins, sha
from pdforge.adapters.github import GitHubValidation, REPOSITORY, code_identity

WORKFLOW = 'repo-audit.yaml'  # Existing default-registered caller; physical workflow is reusable.
PHYSICAL_WORKFLOW = '.github/workflows/pdforge-physical.yaml'
SCHEMA_VERSION = 1
STOPS = {'synthesis': 'Yosys.Synthesis', 'placement': 'OpenROAD.DetailedPlacement',
         'cts': 'OpenROAD.ResizerTimingPostCTS', 'global_route': 'OpenROAD.STAMidPNR-3',
         'detailed_route': 'OpenROAD.DetailedRouting', 'extracted': 'OpenROAD.STAPostPNR'}
CONFIG_KEYS = {'DESIGN_NAME', 'CLOCK_PORT', 'CLOCK_PERIOD', 'DIE_AREA', 'FP_CORE_UTIL',
               'PL_TARGET_DENSITY_PCT', 'MAX_FANOUT_CONSTRAINT', 'MAX_TRANSITION_CONSTRAINT',
               'MAX_CAPACITANCE_CONSTRAINT', 'PL_RESIZER_SETUP_SLACK_MARGIN',
               'PL_RESIZER_HOLD_SLACK_MARGIN', 'GRT_RESIZER_SETUP_SLACK_MARGIN',
               'GRT_RESIZER_HOLD_SLACK_MARGIN', 'GRT_ADJUSTMENT', 'RT_MAX_LAYER'}
HELP_COMMANDS = ('repair_timing', 'repair_design', 'global_route', 'detailed_placement',
                 'estimate_parasitics', 'read_db', 'write_db', 'read_spef', 'report_checks',
                 'pdngen', 'check_power_grid', 'check_antennas', 'check_placement',
                 'read_liberty', 'read_sdc', 'read_verilog', 'write_def')


def engine():
    p = pins()
    return {'image': 'ghcr.io/librelane/librelane@' + p['IMAGE_DIGEST'],
            'librelane': '3.1.0.dev4', 'openroad': p['OPENROAD'], 'pdk': p['PDK'],
            'pdk_name': 'ihp-sg13cmos5l', 'support_tools': p['TOOLS']}


def valid_hash(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def validate_job(job):
    required = {'schema', 'kind', 'stage', 'engine', 'resources', 'files', 'config', 'archive', 'qualify_resume'}
    if not isinstance(job, dict) or set(job)-{'hypothesis'} != required or job['schema'] != SCHEMA_VERSION:
        raise ValueError('Physical manifest schema mismatch')
    if 'hypothesis' in job:
        h=job['hypothesis']
        if not isinstance(h,dict) or set(h)!={'case_id','family','mechanism','evidence'}:
            raise ValueError('Explicit physical hypothesis identity required')
        if any(not isinstance(h[k],str) or not h[k].strip() or len(h[k])>512 for k in ('case_id','family','mechanism')):
            raise ValueError('Invalid physical hypothesis')
        if not isinstance(h['evidence'],list) or not h['evidence'] or not all(valid_hash(v) for v in h['evidence']):
            raise ValueError('Physical hypothesis must cite content evidence')
    if job['kind'] not in ('archive_probe', 'librelane', 'archive_flow') or job['engine'] != engine():
        raise ValueError('Unsupported job or unpinned physical engine')
    if type(job['qualify_resume']) is not bool:
        raise ValueError('Explicit checkpoint qualification flag required')
    if set(job['resources']) != {'wall_s', 'cpu_s', 'disk_bytes', 'memory_bytes', 'threads'}:
        raise ValueError('Incomplete physical resource bounds')
    r = job['resources']
    if any(type(v) is not int or v <= 0 for v in r.values()):
        raise ValueError('Physical resource bounds must be positive integers')
    maximum=5400 if job['kind']=='archive_flow' else 1200
    if not 60 <= r['wall_s'] <= maximum or not 1 <= r['threads'] <= 2:
        raise ValueError('Physical job exceeds reviewed runtime/concurrency envelope')
    if r['cpu_s'] < r['wall_s'] * r['threads'] or r['disk_bytes'] > 12_000_000_000 or not 512_000_000 <= r['memory_bytes'] <= 8_000_000_000:
        raise ValueError('Physical resource reservation is insufficient or unsupported')
    if not isinstance(job['files'], dict) or len(job['files']) > 128:
        raise ValueError('Invalid source inventory')
    for target, item in job['files'].items():
        inside(ROOT / 'pdforge/.local/job-boundary', target)
        if set(item) != {'source', 'sha256'} or not valid_hash(item['sha256']):
            raise ValueError('Source content identity missing')
        source = inside(ROOT, item['source'])
        if not source.is_relative_to(ROOT / 'pdforge/benchmarks') or source.suffix != '.v' or not target.endswith('.v'):
            raise ValueError('Physical source must be an isolated benchmark Verilog input')
    if job['kind'] == 'archive_probe':
        if job['stage'] != 'static' or job['files'] or job['config']:
            raise ValueError('Archive inspection cannot declare a new physical implementation')
        a = job['archive']
        if set(a) != {'artifact_id', 'sha256', 'member', 'source_stage', 'source_run'}:
            raise ValueError('Incomplete archive provenance')
        if type(a['artifact_id']) is not int or a['artifact_id'] <= 0 or not valid_hash(a['sha256']):
            raise ValueError('Archive identity invalid')
        inside(ROOT / 'pdforge/.local/archive-boundary', a['member'])
        if not a['member'].endswith('.odb') or a['source_stage'] not in STOPS or type(a['source_run']) is not int:
            raise ValueError('Unsupported archived database')
    elif job['kind']=='archive_flow':
        registry=load(ROOT/'pdforge/profiles/tripwire/archives.json')
        a=job['archive']
        if not isinstance(a,dict) or a!=registry.get(a.get('profile')):
            raise ValueError('Archive flow requires an exact reviewed source/config/template registry entry')
        if job['config'] or job['stage'] not in STOPS:
            raise ValueError('Archive constraints are immutable; only the stopping stage may change')
        if len(job['files'])>1 or any(target not in a['baseline_inputs'] or not target.startswith('src/') for target in job['files']):
            raise ValueError('Archive flow admits at most one isolated RTL replacement')
    else:
        if job['stage'] not in STOPS or job['archive'] is not None or not job['files']:
            raise ValueError('Staged physical flow needs explicit isolated inputs')
        c = job['config']
        if not isinstance(c, dict) or set(c) - CONFIG_KEYS or not {'DESIGN_NAME','CLOCK_PORT','CLOCK_PERIOD','DIE_AREA'}.issubset(c):
            raise ValueError('Unknown or incomplete config; custom commands/Tcl are not admitted')
        for key in ('DESIGN_NAME', 'CLOCK_PORT'):
            if not isinstance(c[key], str) or not re.fullmatch('[A-Za-z_][A-Za-z0-9_]*', c[key]):
                raise ValueError('Unsafe design/clock name')
        for key, value in c.items():
            if key not in ('DESIGN_NAME','CLOCK_PORT','DIE_AREA','RT_MAX_LAYER') and (finite(value) <= 0):
                raise ValueError('Invalid numeric physical option')
        if not isinstance(c['DIE_AREA'], str) or not re.fullmatch(r'\d+(?:\.\d+)? \d+(?:\.\d+)? \d+(?:\.\d+)? \d+(?:\.\d+)?', c['DIE_AREA']):
            raise ValueError('Explicit numeric die rectangle required')
        if c.get('RT_MAX_LAYER', 'Metal4') not in ('Metal2','Metal3','Metal4','TopMetal1','TopMetal2'):
            raise ValueError('Unknown routing layer')
    return digest(job)


def validate_sources(job):
    validate_job(job)
    checked={}
    for target,item in job['files'].items():
        source=inside(ROOT,item['source'])
        if not source.is_file() or sha(source)!=item['sha256']:
            raise ValueError('Missing or changed isolated source: '+item['source'])
        checked[target]=item['sha256']
    return checked

def archive_probe_job():
    return {'schema': 1, 'kind': 'archive_probe', 'stage': 'static', 'engine': engine(),
            'resources': {'wall_s': 1200, 'cpu_s': 1200, 'disk_bytes': 9_000_000_000,
                          'memory_bytes': 6_000_000_000, 'threads': 1},
            'files': {}, 'config': {}, 'qualify_resume': True,
            'archive': {'artifact_id': 15171349696,
                        'sha256': '12eb42aa16a457521039604eca2a6f750ffe34b20142b675dcbdac34d1f8dd36',
                        'member': 'runs/wokwi/final/odb/tt_um_tripwire.odb',
                        'source_stage': 'extracted', 'source_run': 45926954285}}


def proposal(job, seed=0):
    identity = validate_job(job)
    if seed!=0:raise ValueError('Native seed override unsupported; zero denotes tool defaults, not a controlled seed')
    r = job['resources']
    h=job.get('hypothesis',{})
    return {'family': h.get('family','physical-' + job['kind']), 'mechanism': h.get('mechanism','native pinned ' + job['kind']),
            'expected_effect': 'Execute real native physical tools with exact archived or isolated inputs',
            'falsifier': 'Engine/source mismatch, failed native command, collateral regression or checkpoint difference',
            'baseline': code_identity(), 'patch_hash': identity, 'config_hash': digest(job['config']),
            'tool_hash': digest(job['engine']), 'stage': job['stage'],
            'checks': ['native tool provenance', 'source hashes', 'stage metrics', 'no production mutation'],
            'cost': {'wall_s': r['wall_s'], 'cpu_s': r['cpu_s'], 'disk_bytes': r['disk_bytes'],
                     'remote_minutes': (r['wall_s'] + 59) // 60, 'agent_tokens': 0,
                     'spend_usd': round(0.50*r['wall_s']/1200,2), 'full_flows': int(job['stage'] in ('detailed_route','extracted'))},
            'rollback': 'Discard isolated native outputs; retain failure evidence', 'evidence': [identity,*h.get('evidence',[])], 'seed': seed}


class GitHubPhysical(GitHubValidation):
    """Shares transport/ownership monitoring with the existing registered caller."""
    def plan_job(self, branch, revision, token, job_path, job_sha):
        plan = super().plan(branch, revision, token)
        if not job_path.startswith('pdforge/') or not job_path.endswith('.json') or not valid_hash(job_sha):
            raise ValueError('Job manifest must be published under pdforge/')
        inside(ROOT, job_path)
        plan.update(workflow=WORKFLOW, job_path=job_path, job_sha256=job_sha,
                    job_timeout_minutes=100, scope='native physical experiment; no official signoff')
        return plan

    def dispatch(self, plan):
        head = self.transport('GET', f'repos/{REPOSITORY}/commits/{plan["branch"]}')
        if head['sha'] != plan['revision'] or self.source_identity(plan['revision']) != plan['expected_code_identity']:
            raise ValueError('Published revision/source identity moved')
        for path, expected in plan['expected_sources'].items():
            source = self.transport('GET', f'repos/{REPOSITORY}/contents/{path}?ref={plan["revision"]}')
            if source.get('encoding') != 'base64' or hashlib.sha256(base64.b64decode(source['content'])).hexdigest() != expected:
                raise ValueError('Published job or workflow differs')
        self.transport('POST', f'repos/{REPOSITORY}/actions/workflows/{WORKFLOW}/dispatches',
                       {'ref': plan['branch'], 'inputs': {'pdforge_token': plan['token'],
                           'pdforge_mode': 'physical', 'pdforge_manifest': plan['job_path'],
                           'pdforge_manifest_sha256': plan['job_sha256']}})


def dispatch(ledger, eid, branch, revision, job_path, *, authorized=False, bridge=None):
    if not authorized:
        raise PermissionError('Native physical resource authorization required')
    row = next(r for r in ledger.rows() if r['id'] == eid)
    if row['state'] != 'queued' or row['backend'] != 'github':
        raise ValueError('Physical dispatch requires an unsubmitted GitHub reservation')
    path = inside(ROOT, job_path); job = load(path); identity = validate_job(job)
    validate_sources(job)
    p = json.loads(row['proposal']); expected = proposal(job, p['seed'])
    if any(p[k] != expected[k] for k in ('baseline','patch_hash','config_hash','tool_hash','stage','cost')):
        raise ValueError('Physical reservation is not bound to job/source/resources')
    bridge = bridge or GitHubPhysical()
    plan = bridge.plan_job(branch, revision, row['fingerprint'], job_path, sha(path))
    plan.update(actor_id=bridge.identity()['id'], expected_code_identity=p['baseline'],
                job_identity=identity, kind=job['kind'], resources=job['resources'],
                expected_sources={job_path: sha(path), PHYSICAL_WORKFLOW: sha(ROOT/PHYSICAL_WORKFLOW),
                                  '.github/workflows/repo-audit.yaml': sha(ROOT/'.github/workflows/repo-audit.yaml')})
    ledger.prepare_dispatch(eid, plan)
    bridge.dispatch(plan)
    run = bridge.discover(plan)
    if run:
        ledger.transition(eid, 'running', remote_id=str(run['id']))
    return plan


def accept_result(ledger, eid, directory):
    row = next(r for r in ledger.rows() if r['id'] == eid)
    event = ledger.db.execute("SELECT data FROM events WHERE experiment=? AND kind='dispatch-plan'", (eid,)).fetchone()
    if row['state'] not in ('running','failed') or not event:
        raise ValueError('Physical experiment is not awaiting native evidence')
    poll=ledger.db.execute("SELECT data FROM events WHERE experiment=? AND kind='remote-poll' ORDER BY seq DESC LIMIT 1",(eid,)).fetchone()
    if not poll:raise ValueError('Missing terminal owned remote receipt')
    remote=json.loads(poll[0])
    if remote.get('status')!='completed':raise ValueError('Owned native workflow is not terminal')
    plan = json.loads(event[0]); root = Path(directory)
    r = load(root/'physical_result.json')
    for field, expected in {'token': plan['token'], 'revision': plan['revision'],
                            'run_id': row['remote_id'], 'job_identity': plan['job_identity']}.items():
        if str(r.get(field)) != str(expected):
            raise ValueError('Physical artifact identity mismatch: ' + field)
    if str(r.get('attempt'))!=str(remote.get('attempt')):raise ValueError('Native attempt differs from terminal receipt')
    if r.get('code_identity')!=plan.get('expected_code_identity'):raise ValueError('Native executable/config/fixture identity mismatch')
    if r.get('actual_openroad_version')!=engine()['openroad'] and r.get('execution_status')=='completed':raise ValueError('Actual native OpenROAD version not pinned')
    if r.get('engine') != engine() or r.get('official_signoff') is not False:
        raise ValueError('Physical engine/signoff policy mismatch')
    from .physical_artifacts import verify_files,authenticated_archive,inspect
    archive=authenticated_archive(ledger,eid,root)
    zipped,result_hash,_=inspect(archive)
    if zipped!=r or result_hash!=sha(root/'physical_result.json'):raise ValueError('Native result differs from authenticated archive')
    verify_files(ledger,eid,root,r)
    if not r.get('files'):
        raise ValueError('Native evidence files missing')
    success = r.get('execution_status') == 'completed' and remote.get('conclusion')=='success'
    if row['state']=='failed' and success:raise ValueError('Failed remote run cannot become successful')
    result = {'status': 'pass' if success else 'fail', 'evidence': sha(root/'physical_result.json'),
              'native_execution': success, 'kind': r['kind'], 'stage': r['stage'],
              'checkpoint': r.get('checkpoint'), 'physical_feasible':r.get('physical_feasible'), 'official_signoff': False,
              'physical_qualified': False, 'failure': r.get('failure')}
    if row['state']=='running':
        ledger.transition(eid, 'completed' if success else 'failed', result=result)
    else:
        # A poll already recorded remote failure; attach authenticated diagnostic
        # evidence without rewriting that immutable terminal outcome.
        ledger.event(eid,'physical-failure-evidence',result)
    if r.get('usage'):
        ledger.record_usage(eid, {k: v for k, v in r['usage'].items()
                                if k in ('wall_s','cpu_s','disk_bytes') and v is not None})
    if ledger.disk_mode()=='concurrent-retained':
        paths=[root.resolve()]
        archive=Path(str(root.resolve())+'.zip')
        if archive.is_file():paths.append(archive)
        terminal=json.loads(row['result']) if row['state']=='failed' else result
        terminal_evidence=(terminal or {}).get('evidence') or (terminal or {}).get('remote',{}).get('evidence')
        result['resource_release']=ledger.release_executor(eid,terminal_evidence,paths)
    return result
