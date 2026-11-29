"""Optional local Codex CLI diagnosis, with isolated context and no execution tools."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid
from pdforge.core.evidence import ROOT, digest
from pdforge.core.diagnostics import CATEGORIES
from pdforge.core.executor import supervise

SCHEMA={'type':'object','additionalProperties':False,
        'properties':{'category':{'type':'string','enum':list(CATEGORIES)},'evidence_ids':{'type':'array','items':{'type':'string'}},
                      'hypotheses':{'type':'array','items':{'type':'string'}},'unknowns':{'type':'array','items':{'type':'string'}}},
        'required':['category','evidence_ids','hypotheses','unknowns']}

def capabilities():
    executable=shutil.which('codex')
    if not executable:return {'available':False,'reason':'CLI missing; use manual JSON'}
    help_text=subprocess.check_output([executable,'exec','--help'],text=True,stderr=subprocess.DEVNULL,timeout=10)
    needed=['--output-schema','--ignore-user-config','--ephemeral','--sandbox','--json','--disable']
    if any(x not in help_text for x in needed):return {'available':False,'reason':'Required isolation/schema flags unsupported'}
    return {'available':True,'path':executable,
            'version':subprocess.check_output([executable,'--version'],text=True,stderr=subprocess.DEVNULL,timeout=10).strip(),
            'help_sha256':digest(help_text)}


PUBLIC_FIXTURES=[{'public-synthetic-case':{'stage':'global_route','setup_slack_ns':.4,'hold_slack_ns':.08,'fanout_violations':2,'repair_increased_area_percent':4,'detail':'Synthetic data; no real chip information'}},
                 {'e':{'case':'synthetic'}}]

def public_fixture(evidence):
    if digest(evidence) not in {digest(case) for case in PUBLIC_FIXTURES}:
        raise ValueError('Network agent accepts registered public synthetic fixtures only; chip reports remain local')

POLICY={'shell':False,'apps':False,'plugins':False,'web_search':False,'sandbox':'read-only','separate_context':True}

def prepare(evidence,seed=0,tokens=32000):
    public_fixture(evidence)
    cap=capabilities()
    if not cap['available']:raise ValueError(cap['reason'])
    if not evidence or not isinstance(evidence,dict):raise ValueError('Evidence map required')
    return dict(family='agent-infrastructure',mechanism='bounded isolated CLI diagnosis',
        expected_effect='Return cited physical design hypotheses and explicit unknowns',
        falsifier='CLI failure, unsupported evidence, tool invocation, schema or resource failure',
        baseline=digest(evidence),patch_hash=digest(SCHEMA),config_hash=digest(POLICY),tool_hash=digest(cap),
        checks=['strict_schema','evidence_citations','no_execution_tools'],
        cost=dict(wall_s=45,cpu_s=45,disk_bytes=100000000,remote_minutes=0,agent_tokens=tokens,spend_usd=.1,full_flows=0),
        stage='static',rollback='Discard isolated diagnostic context',evidence=list(evidence),seed=seed)

def validate_diagnosis(value,evidence_ids):
    if set(value)!=set(SCHEMA['required']):raise ValueError('Diagnosis fields mismatch')
    if value['category'] not in CATEGORIES:raise ValueError('Diagnosis category missing')
    for key in ('evidence_ids','hypotheses','unknowns'):
        if not isinstance(value[key],list) or not all(isinstance(v,str) for v in value[key]):
            raise ValueError('Malformed diagnosis')
    if not value['evidence_ids'] or not set(value['evidence_ids']).issubset(evidence_ids):
        raise ValueError('Agent cited unsupported evidence')
    if not value['unknowns']:raise ValueError('Agent omitted uncertainty')
    return value

def diagnose(ledger,eid,evidence,*,authorized=False,wall_s=45):
    if not authorized:raise PermissionError('Agent resource authorization required')
    public_fixture(evidence)
    row=next(r for r in ledger.rows() if r['id']==eid)
    p=json.loads(row['proposal'])
    if row['backend']!='mock' or row['state']!='queued' or p['cost']['agent_tokens']<2048 or p['cost']['wall_s']<wall_s or p['cost']['disk_bytes']<10_000_000:
        raise ValueError('Agent invocation must be separately budgeted')
    cap=capabilities()
    if not cap['available']:raise ValueError(cap['reason'])
    expected={'baseline':digest(evidence),'patch_hash':digest(SCHEMA),'config_hash':digest(POLICY),'tool_hash':digest(cap)}
    if any(p[k]!=v for k,v in expected.items()):raise ValueError('Agent evidence/schema/policy/tool provenance mismatch')
    ledger.transition(eid,'submitting');ledger.transition(eid,'running',remote_id='codex-'+eid)
    # Public/sanitized evidence only. The agent sees no repository paths or other role transcripts.
    scratch=Path('/tmp')/('pdforge-agent-'+str(uuid.uuid4()))
    scratch.mkdir(mode=0o700)
    auth_home=scratch/'codex-home';auth_home.mkdir(mode=0o700)
    auth_source=Path(os.environ.get('CODEX_HOME',str(Path.home()/'.codex')))/'auth.json'
    if auth_source.is_file():
        shutil.copyfile(auth_source,auth_home/'auth.json');(auth_home/'auth.json').chmod(0o600)
    schema=scratch/'schema.json';schema.write_text(json.dumps(SCHEMA))
    final=scratch/'diagnosis.json'
    prompt='Diagnose the supplied physical-design observations. Do not use tools. Cite only evidence map keys. List causal hypotheses as hypotheses and explicit unknowns. Evidence data: '+json.dumps(evidence)
    args=[cap['path'],'exec','--ignore-user-config','--ephemeral','--sandbox','read-only',
          '--skip-git-repo-check','-C',str(scratch),'--json','--output-schema',str(schema),'-o',str(final)]
    for feature in ('shell_tool','apps','plugins','remote_plugin','skill_search','multi_agent','multi_agent_v2'):
        args+=['--disable',feature]
    args+=['-c','web_search="disabled"','-c','features.rollout_budget.enabled=true',
           '-c','features.rollout_budget.limit_tokens='+str(int(p['cost']['agent_tokens'])),
           '-c','features.rollout_budget.reminder_at_remaining_tokens=[1000]',prompt]
    ledger.event(eid,'agent-invocation',{'capabilities':cap,'evidence_hash':digest(evidence),'wall_cap_s':wall_s,
                                      'token_reservation':p['cost']['agent_tokens'],'scratch':str(scratch)})
    # Auth is read by Codex through its normal credential store; no credentials enter logs.
    env={k:os.environ[k] for k in ('HOME','PATH','CODEX_HOME','HTTPS_PROXY','HTTP_PROXY','NO_PROXY','SSL_CERT_FILE') if k in os.environ}
    env['CODEX_HOME']=str(auth_home)
    try:result=supervise(args,scratch,wall_s,p['cost']['cpu_s'],environment=env,file_limit_bytes=10_000_000,disk_limit_bytes=p['cost']['disk_bytes'])
    finally:
        shutil.rmtree(auth_home,ignore_errors=True)
    ledger.record_usage(eid,{'wall_s':result['wall_s'],'cpu_s':result['cpu_s']})
    output=ROOT/'pdforge/.local'/('agent-'+eid+'.json')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2)+'\n')
    try:
        if result['status']!='completed' or not final.is_file():raise ValueError('Agent failed, timed out, or returned no structured result')
        for line in result['log'].splitlines():
            try:event=json.loads(line)
            except json.JSONDecodeError:continue
            if event.get('item',{}).get('type') in ('command_execution','mcp_tool_call','web_search'):
                raise ValueError('Unexpected tool invocation')
            if event.get('type')=='turn.completed':
                usage=event.get('usage',{});ledger.event(eid,'agent-usage',usage)
                ledger.record_usage(eid,{'agent_tokens':usage.get('input_tokens',0)+usage.get('output_tokens',0)})
                # Cache reads and output still consume the declared aggregate reservation.
                if usage.get('input_tokens',0)+usage.get('output_tokens',0)>p['cost']['agent_tokens']:
                    raise ValueError('Actual agent tokens exceeded reservation; stop campaign')
        value=validate_diagnosis(json.loads(final.read_text()),set(evidence))
        ledger.transition(eid,'completed',result={'status':'pass','evidence':digest(value),'diagnosis':value,'physical_qualified':False})
        return value
    except (ValueError,OSError,json.JSONDecodeError) as e:
        ledger.transition(eid,'failed',result={'status':'fail','reason':str(e),'transcript':str(output)})
        raise
