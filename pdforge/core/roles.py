"""Independent-context hypothesis roles. Their output cannot dispatch an experiment."""
from copy import deepcopy
from .diagnostics import CATEGORIES,INTERACTIONS
from .evidence import digest
from .planner import context

DIAGNOSIS_SCHEMA={'type':'object','additionalProperties':False,
 'properties':{'category':{'type':'string','enum':list(CATEGORIES)},'evidence_ids':{'type':'array','items':{'type':'string'}},
               'hypotheses':{'type':'array','items':{'type':'string'}},'unknowns':{'type':'array','items':{'type':'string'}}},
 'required':['category','evidence_ids','hypotheses','unknowns']}
HYPOTHESIS_FIELDS={'category','family','mechanism','expected_effect','falsifier','required_evidence','collateral_checks','evidence_ids','unknowns'}
HYPOTHESIS_SCHEMA={'type':'object','additionalProperties':False,'properties':{
 k:({'type':'string','enum':list(CATEGORIES)} if k=='category' else
    {'type':'array','items':{'type':'string'}} if k in ('required_evidence','collateral_checks','evidence_ids','unknowns') else {'type':'string'})
 for k in sorted(HYPOTHESIS_FIELDS)},'required':sorted(HYPOTHESIS_FIELDS)}
REVIEW_SCHEMA={'type':'object','additionalProperties':False,'properties':{
 'worth_investigating':{'type':'array','items':{'type':'string'}},'concerns':{'type':'array','items':{'type':'string'}},
 'evidence_ids':{'type':'array','items':{'type':'string'}},'unknowns':{'type':'array','items':{'type':'string'}}},
 'required':['worth_investigating','concerns','evidence_ids','unknowns']}
SCHEMAS={'diagnosis':DIAGNOSIS_SCHEMA,**{r:HYPOTHESIS_SCHEMA for r in ('rtl_proposal','physical_proposal','alternative_proposal')},'skeptical_review':REVIEW_SCHEMA}

def validate_output(role,value,evidence_ids,hypothesis_ids=()):
    if role not in SCHEMAS or not isinstance(value,dict) or set(value)!=set(SCHEMAS[role]['required']):
        raise ValueError('Role/schema mismatch')
    for name,definition in SCHEMAS[role]['properties'].items():
        v=value[name]
        if definition['type']=='array':
            if not isinstance(v,list) or not all(isinstance(x,str) and x for x in v):raise ValueError('Invalid role list: '+name)
        elif not isinstance(v,str) or not v.strip():raise ValueError('Missing role string: '+name)
        if 'enum' in definition and v not in definition['enum']:raise ValueError('Unknown category')
    if not value['evidence_ids'] or not set(value['evidence_ids']).issubset(evidence_ids):raise ValueError('Uncited or unsupported role evidence')
    if not value['unknowns']:raise ValueError('Role omitted uncertainty')
    if role.endswith('_proposal'):
        if not set(INTERACTIONS[value['category']]).issubset(value['collateral_checks']):raise ValueError('Proposal omitted collateral checks')
        if not value['required_evidence']:raise ValueError('Hypothesis requires an evidence acquisition plan')
    if role=='skeptical_review' and not set(value['worth_investigating']).issubset(hypothesis_ids):
        raise ValueError('Reviewer referenced an unknown hypothesis')
    return value


def roundtable(evidence,invoke):
    """Sequential by default. Each provider call gets a fresh, narrow value context.
    `invoke` must be an owner-configured manual/mock/budgeted adapter, never agent shell.
    """
    evidence=deepcopy(evidence)
    ids=set(evidence);records=[]
    def call(role,extras=None,hypothesis_ids=()):
        ctx=context(role,deepcopy(evidence))
        if extras:ctx.update(deepcopy(extras))
        request_hash=digest(ctx)
        output=validate_output(role,invoke(role,deepcopy(ctx)),ids,hypothesis_ids)
        records.append({'role':role,'request_hash':request_hash,'output_hash':digest(output)})
        return deepcopy(output)
    diagnosis=call('diagnosis')
    proposals={}
    for role in ('rtl_proposal','physical_proposal','alternative_proposal'):
        value=call(role,{'diagnosis':diagnosis})
        proposals[digest(value)]={'role':role,'hypothesis':value}
    review=call('skeptical_review',{'diagnosis':diagnosis,'hypotheses':proposals},set(proposals))
    return {'diagnosis':diagnosis,'hypotheses':proposals,'review':review,'role_records':records,
            'scope':'Hypothesis generation only; materialized patch, correctness, independent experiment review and budgets still required',
            'dispatch_authorized':False,'physical_qualified':False}
