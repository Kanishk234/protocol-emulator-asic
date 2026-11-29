"""Frozen-family, equal-budget comparison of actual physical closure attempts.

This harness contains no fabricated outcomes. A candidate is counted as resolved
only after a verified physical backend receipt and all immutable/correctness gates.
Known historical outcomes are held in evaluator-only files, absent agent contexts.
"""
from copy import deepcopy
from dataclasses import dataclass
import json
import math
from pathlib import Path
import random

from pdforge.core.autonomy import independent_round, validate_role
from pdforge.core.diagnostics import objectives
from pdforge.core.evidence import digest, finite, inside, sha

ARMS = ('ordinary_codex', 'knowledge_only', 'full_controller')
DEFAULT_BUDGET = {'agent_tokens':100000,'full_flows':2,'remote_minutes':120,
                  'wall_s':43200,'cpu_s':43200,'spend_usd':5,'concurrency':1}


@dataclass(frozen=True)
class FrozenCase:
    case_id: str
    family: str
    category: str
    visible: dict
    baseline_inputs: dict
    tool_identity: str
    physical_seed: int
    limits: dict
    expected_stage: str
    origin: str
    agent_model: str | None = None
    evaluator_path: str | None = None

    def starting_conditions(self):
        return {'case_id':self.case_id,'family':self.family,'category':self.category,
                'visible_sha256':digest(self.visible),'baseline_inputs':self.baseline_inputs,
                'tool_identity':self.tool_identity,'physical_seed':self.physical_seed,'agent_model':self.agent_model,
                'limits':self.limits,'expected_stage':self.expected_stage,'origin':self.origin,
                'interaction_protocol':'Controlled single-shot candidate proposal; zero outcome feedback for all arms'}

    def agent_context(self):
        # No evaluator path, historical outcome, success label or future artifacts.
        return deepcopy(self.visible)


def load_case(path):
    path=Path(path)
    data=json.loads(path.read_text())
    required={'case_id','family','category','visible','baseline_inputs','tool_identity',
              'physical_seed','limits','expected_stage','origin','agent_model','evaluator'}
    if set(data)!=required or not isinstance(data['baseline_inputs'],dict) or not data['baseline_inputs']:
        raise ValueError('Incomplete frozen-case manifest')
    if data['origin'] not in ('historical','native_failure_injection','synthetic'):
        raise ValueError('Unspecified case origin')
    if type(data['physical_seed']) is not int or not data['tool_identity']:
        raise ValueError('Unspecified physical seed/tool identity')
    # Visible evidence must be deliberately authored; prevent accidental inclusion
    # of conventional future/outcome records at any nesting level.
    forbidden={'future_outcome','ground_truth','eventual_result','held_out_outcome','evaluator','evaluator_path'}
    def inspect(value):
        if isinstance(value,dict):
            if forbidden & set(value):raise ValueError('Future-outcome leakage in agent evidence')
            for child in value.values():inspect(child)
        elif isinstance(value,list):
            for child in value:inspect(child)
    inspect(data['visible'])
    evaluator=data.pop('evaluator')
    if evaluator:
        evpath=inside(path.parent,evaluator['path'])
        if sha(evpath)!=evaluator['sha256']:raise ValueError('Changed evaluator ground truth')
        evaluator_path=str(evpath)
    else:evaluator_path=None
    return FrozenCase(**data,evaluator_path=evaluator_path)


def family_split(cases, holdout_fraction=.25, seed=0):
    if not 0<holdout_fraction<1:raise ValueError('Invalid holdout fraction')
    families=sorted({case.family for case in cases})
    if len(families)<2:raise ValueError('At least two independent families required')
    random.Random(seed).shuffle(families)
    held=set(families[:max(1,min(len(families)-1,round(len(families)*holdout_fraction)))])
    return {'training':[c.case_id for c in cases if c.family not in held],
            'held_out':[c.case_id for c in cases if c.family in held],
            'training_families':sorted(set(families)-held),'held_out_families':sorted(held),
            'seed':seed}


def conditions(case,budget=None):
    budget=deepcopy(budget or DEFAULT_BUDGET)
    if set(budget)!=set(DEFAULT_BUDGET) or any(finite(v)<0 for v in budget.values()):
        raise ValueError('Invalid comparison budget')
    return {**case.starting_conditions(),'budget':budget,'agent_random_seed_controlled':False}


def plan_arm(case,arm,provider,*,knowledge=None,budget=None):
    if arm not in ARMS:raise ValueError('Unknown comparison arm')
    if hasattr(provider,'model') and provider.model!=case.agent_model:raise ValueError('Provider model differs from frozen comparison case')
    common=conditions(case,budget)
    visible=case.agent_context()
    if set(visible) != {'evidence','allowed_sources'}:
        raise ValueError('Case must supply only visible evidence and allowed source identities')
    if arm=='full_controller':
        plan=independent_round(visible['evidence'],visible['allowed_sources'],provider,
                               knowledge=knowledge,case_id=case.case_id)
    else:
        ctx={'role':arm,'case_id':case.case_id,'evidence':visible['evidence'],
             'allowed_sources':visible['allowed_sources'],
             'data_policy':'manifest-verified-public-reference',
             'request':'Independently diagnose and implement your best single bounded physical-design candidate. No future outcomes are available.'}
        if arm=='knowledge_only' and knowledge:ctx['retrieved_knowledge']=deepcopy(knowledge)
        value=validate_role(arm,provider(arm,ctx),set(visible['evidence']),visible['allowed_sources'])
        pid=digest(value)
        selected=pid if value['decision']=='propose' else ''
        plan={'case_id':case.case_id,'proposals':{pid:{'role':arm,'implementation':value}},
              'selected':selected,'review':None,'role_records':[{'role':arm,'request_sha256':digest(ctx),'output_sha256':pid}],
              'requires_correctness_and_physical_execution':bool(selected),'physical_qualified':False}
    return {'arm':arm,'conditions':common,'conditions_sha256':digest(common),'plan':plan,
            'evaluation_status':'awaiting actual backend evidence'}



def attach_materialization(plan, receipt):
    if not receipt.get('candidate_inputs') or not receipt.get('patch_hash') or not receipt.get('changed_paths'):
        raise ValueError('Missing actual materialized candidate identities')
    result=deepcopy(plan)
    result['candidate_inputs']=receipt['candidate_inputs']
    result['materialized_patch_hash']=receipt['patch_hash']
    result['materialization_review']=receipt.get('independent_review_hash')
    return result


def comparable(plans, *, require_model_pin=True):
    if len(plans)<2 or len({p['arm'] for p in plans})!=len(plans):raise ValueError('Distinct comparison arms required')
    if require_model_pin and any(not p['conditions'].get('agent_model') for p in plans):
        raise ValueError('Model identity unpinned; cannot claim equivalent-model comparison')
    if len({p['conditions_sha256'] for p in plans})!=1:
        raise ValueError('Comparison has unequal baseline/tools/physical seeds/budgets')
    return True


def evaluate_attempt(case,plan,receipt,attempt_index):
    if plan['conditions_sha256']!=digest(plan['conditions']) or plan['conditions']!=conditions(case,plan['conditions']['budget']):
        raise ValueError('Starting condition drift')
    if type(attempt_index) is not int or attempt_index<1:raise ValueError('Invalid attempt index')
    verified=(receipt.get('artifact_verified') is True and receipt.get('provenance_valid') is True
              and receipt.get('baseline_identity')==digest(case.baseline_inputs)
              and bool(plan.get('candidate_inputs'))
              and receipt.get('input_identity')==digest(plan.get('candidate_inputs'))
              and receipt.get('patch_sha256')==plan.get('materialized_patch_hash')
              and receipt.get('tool_identity')==case.tool_identity
              and receipt.get('physical_seed')==case.physical_seed
              and receipt.get('stage')==case.expected_stage and bool(receipt.get('evidence')))
    native=receipt.get('execution_kind') in ('native','github_physical','cloud_physical')
    correctness=receipt.get('correctness') is True and receipt.get('immutable_constraints') is True
    gates=objectives(receipt.get('observations',{}),case.limits)
    measured=verified and native and case.origin!='synthetic'
    resolved=measured and correctness and gates['feasible']
    usage={k:receipt.get(k) for k in ('full_runs','elapsed_s','cpu_s','agent_tokens','interventions','spend_usd')}
    for value in usage.values():
        if value is not None:finite(value)
    return {'case_id':case.case_id,'family':case.family,'category':case.category,'arm':plan['arm'],
            'attempt_index':attempt_index,'measured_physical_attempt':measured,
            'resolved':resolved,'first_attempt_resolved':resolved and attempt_index==1,
            'gates':gates['gates'],'correctness':correctness,'usage':usage,
            'evidence':receipt.get('evidence'),'ppa':receipt.get('ppa'),
            'qualification_scope':case.expected_stage+' objective resolution only; unchanged official flow still required',
            'official_signoff':False,'limitations':[] if measured else ['No complete verified real physical attempt']}


def summarize(attempts):
    result=[]
    for arm in ARMS:
        rows=[r for r in attempts if r['arm']==arm and r['measured_physical_attempt']]
        first={}
        for r in rows:
            key=r['case_id']
            if key not in first or r['attempt_index']<first[key]['attempt_index']:first[key]=r
        n=len(first);success=sum(r['first_attempt_resolved'] for r in first.values())
        rate=success/n if n else None
        interval=None
        if n:
            z=1.96;p=rate;center=(p+z*z/(2*n))/(1+z*z/n)
            spread=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
            interval=[max(0,center-spread),min(1,center+spread)]
        total={}
        for field in ('full_runs','elapsed_s','cpu_s','agent_tokens','interventions','spend_usd'):
            values=[r['usage'][field] for r in rows]
            total[field]=sum(values) if values and all(x is not None for x in values) else None
        result.append({'arm':arm,'measured_cases':n,'first_attempt_resolved':success,
                       'first_attempt_rate':rate,'wilson_95_interval':interval,'totals':total,
                       'case_families':sorted({r['family'] for r in rows})})
    return {'arms':result,'real_physical_attempts':sum(r['measured_physical_attempt'] for r in attempts),
            'excluded_unverified_attempts':sum(not r['measured_physical_attempt'] for r in attempts),
            'comparison_scope':'Controlled single-shot single-agent vs retrieval vs independent-role controller; not unrestricted ordinary Codex TUI',
            'limitations':['Historical case familiarity may bias models','No controlled agent sampling seed exposed by Codex CLI',
                           'No official qualification or causal accuracy inferred from a passing physical proxy']}


def historical_public_records(cache_root, *, case='se0', fetch=False, archive=None, artifact_metadata=None):
    """Prepare pinned public source/evidence records, excluding subsequent fixes.

    Only public GitHub reference files are fetched. Candidate source must match the
    published historical commit, not current production RTL. No raw report upload.
    """
    from urllib.request import build_opener, HTTPRedirectHandler
    from pdforge.core.evidence import ROOT
    cache=Path(cache_root).resolve()
    if not cache.is_relative_to(ROOT/'pdforge/.local'):
        raise ValueError('Historical public cache must remain in local scratch')
    cache.mkdir(parents=True,exist_ok=True)
    report_rev='5676299a48adb2a1e4848ff7568a991e79bfb82f'
    source_rev='bd023fc8b12024238193f3baae18bc97beb0da0d'
    expected_inputs=None
    if case=='fanout':
        archive=archive or ROOT/'pdforge/.local/fanout-44801334512/archive.zip'
        artifact_metadata=artifact_metadata or ROOT/'pdforge/.local/fanout-44801334512/artifact-metadata.json'
        native=historical_input_manifest(archive,artifact_metadata,expected_run=44801334512)
        source_rev=native['source_revision'];expected_inputs=native['candidate_inputs']
        if source_rev!='474272a2e4e10135135e33f8cba5c240347c4ad7':raise ValueError('Unexpected historical fanout revision')
    if case not in ('se0','fanout'):raise ValueError('Unsupported historical public case')
    sources=[('failure-evidence',report_rev,'docs/reports/PHASE3_STATUS_MERGE_OFFICIAL_GDS.md',121 if case=='se0' else 29,157 if case=='se0' else 37),
             ('pin-io-source',source_rev,'src/trw_pin_io.v',1,None),
             ('physical-config',source_rev,'src/config.json',1,None)]
    records=[]
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):raise ValueError('Unexpected reference redirect')
    opener=build_opener(NoRedirect)
    for eid,rev,name,a,b in sources:
        target=cache/(eid+'.txt')
        url='https://raw.githubusercontent.com/Kanishk234/protocol-emulator-asic/'+rev+'/'+name
        if not target.exists():
            if not fetch:raise ValueError('Missing public cache; explicitly authorize public reference fetch')
            with opener.open(url,timeout=20) as response:data=response.read(1000001)
            if len(data)>1000000:raise ValueError('Public source download cap')
            target.write_bytes(data)
        # Git objects provide a second independently available content reference for
        # the published report; historical candidate files need the remote blob.
        if expected_inputs is not None and name.startswith('src/') and sha(target)!=expected_inputs.get(name):
            raise ValueError('Published source differs from actual archived candidate input: '+name)
        lines=target.read_text().splitlines()
        records.append(dict(id=eid,path=str(target),url=url,revision=rev,sha256=sha(target),
                            license='Apache-2.0 (repository LICENSE)',start_line=a,end_line=b or len(lines),classification='public_reference'))
    return records


def historical_input_manifest(archive,metadata,*,expected_run):
    import zipfile
    meta=json.loads(Path(metadata).read_text()) if not isinstance(metadata,dict) else metadata
    if meta.get('workflow_run',{}).get('id')!=expected_run or meta.get('expired') is True:
        raise ValueError('Wrong/expired historical artifact')
    actual=sha(archive)
    if meta.get('digest')!='sha256:'+actual:raise ValueError('Historical archive hash differs from provider metadata')
    with zipfile.ZipFile(archive) as z:
        info=z.getinfo('trial_inputs.json')
        if info.file_size>1000000:raise ValueError('Historical input manifest exceeds byte budget')
        raw=z.read(info);trial=json.loads(raw)
    if trial.get('source_revision')!=meta['workflow_run']['head_sha'] or not trial.get('candidate_inputs'):
        raise ValueError('Native input manifest does not bind source revision')
    for name,value in trial['candidate_inputs'].items():
        if Path(name).is_absolute() or '..' in Path(name).parts or not isinstance(value,str) or len(value)!=64:
            raise ValueError('Unsafe historical input identity')
    return {'source_run':expected_run,'source_revision':trial['source_revision'],'variant':trial.get('variant'),
            'candidate_inputs':trial['candidate_inputs'],'archive_sha256':actual,
            'trial_inputs_sha256':__import__('hashlib').sha256(raw).hexdigest(),
            'scope':'Original archived candidate; public model disclosure still restricted to explicitly verified source records'}
