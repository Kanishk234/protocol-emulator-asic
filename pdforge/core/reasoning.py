"""Evidence-directed PD triage and measurable stagnation diagnostics.
Rules generate falsifiable hypotheses, never claim a causal proof from a scalar.
"""
from collections import defaultdict
from .diagnostics import INTERACTIONS, objectives
from .evidence import finite, digest

RECIPES = {
 'placement': ('Placement legality, macro channels or pin access', 'Inspect unplaced/overlap rows and DEF locations; compare density by region', ['DEF','macro placement','pin-access/legality report']),
 'congestion': ('Routing demand exceeds local or layer capacity', 'Compare per-layer overflow and region demand at matched placement/route stages', ['congestion report','layer capacities','macro channels']),
 'routing': ('Guide, connectivity or detailed-route convergence failure', 'Locate failed nets and compare repair iteration chronology', ['route log','guide','DEF','disconnected-pin report']),
 'cts': ('Clock load, skew or clock-network electrical repair', 'Separate launch/capture latency and uncertainty from data delay across corners', ['clock paths','clock-net slew/cap','CTS log']),
 'setup': ('Data/clock delay or extraction-stage mismatch', 'Match ordered pin transitions; partition arrival/required deltas and hold-repair contribution', ['setup paths','all corners','SPEF provenance','hold repair log']),
 'hold': ('Short data paths or clock skew; setup collateral possible', 'Match minimum paths and clock latencies; quantify setup loss from each repair', ['hold paths','clock paths','setup paths']),
 'electrical': ('Driver load, fanout or slew violation', 'Identify exact net/driver and repair chronology, then recheck setup/hold/area', ['slew/cap/fanout report','netlist','repair log']),
 'antenna': ('Process antenna ratio exceeded on a routed net', 'Identify net/layer/ratio and verify diode/jumper repair against DRC and timing', ['antenna rule report','routed net','diode count']),
 'drc': ('Geometric rule violation or insufficient pin access', 'Identify exact rule/location/layer; distinguish transient iterations from final DRC', ['final DRC report','rule deck revision','layout geometry']),
 'lvs': ('Extracted connectivity differs from reference', 'Compare exact unmatched devices/nets and supplies before any timing tuning', ['LVS comparison','extraction log','netlist','macro views']),
 'pdn': ('Supply connectivity, IR drop or current density failure', 'Inspect disconnected power shapes and sources; use load/corner-specific voltage limits', ['PDN connectivity','IR report','power sources','current assumptions']),
 'area': ('Cell/repair/macro area exceeds immutable constraint', 'Separate fillers, macros, stdcells and repair growth before ranking cell count', ['area breakdown','repair cell count','floorplan']),
 'utilization': ('Density or usable placement area incompatible with objective', 'Check denominator and blockages, then compare congestion and timing collateral', ['core area','placement blockages','utilization definition'])}

def triage(metrics, limits=None):
    observations=metrics.get('observations',[])
    evidence={digest(o['evidence']):o for o in observations if o.get('evidence')}
    grouped=defaultdict(list)
    for eid,o in evidence.items():grouped[o['category']].append((eid,o))
    custom=objectives({o['key']:o for o in observations},limits or {}) if limits else {'gates':{},'feasible':False}
    results=[]
    for category,(cause,falsifier,required) in RECIPES.items():
        rows=grouped.get(category,[])
        violations=[]
        for eid,o in rows:
            if '__iter:' in o['key']:continue
            value=finite(o['value'])
            # Only defined violation-count metrics and negative slack have generic limits.
            violation=(category in ('setup','hold') and value<0 and o['unit']=='ns') or (
                o['unit']=='count' and value>0 and any(x in o['key'] for x in ('violation','violating','vio__count','errors','error__count','unplaced','overflow','disconnected')))
            if violation or custom['gates'].get(o['key'])=='fail':violations.append(eid)
        results.append({'category':category,'status':'observed_failure' if violations else 'observed_no_generic_failure' if rows else 'unknown',
                        'hypothesis':cause if violations else None,'evidence_ids':violations,
                        'falsifier':falsifier,'required_evidence':required,
                        'collateral_checks':INTERACTIONS[category],
                        'unknowns':['Metric absence is not a pass','Causal diagnosis needs path/net/location evidence']})
    return {'categories':results,'evidence':evidence,'configured_gates':custom['gates'],'official_signoff':False}

def stagnation(history):
    """History contains only measured objective gate results, ordered by experiment."""
    signatures=[]
    for row in history:
        gates=row.get('gates',{})
        if not gates or any(v not in ('pass','fail') for v in gates.values()):
            return {'action':'collect_missing_evidence','reason':'Incomplete multi-objective observations'}
        signatures.append(tuple(sorted(k for k,v in gates.items() if v=='fail')))
    if signatures and not signatures[-1]:return {'action':'independent_review','reason':'All observed gates pass; remaining qualification still required'}
    if len(signatures)>=4 and signatures[-1]==signatures[-3] and signatures[-2]==signatures[-4] and signatures[-1]!=signatures[-2]:
        return {'action':'rediagnose','reason':'Cross-objective oscillation','failure_sets':signatures[-4:],
                'recovery':['Analyze shared constraint interaction','Require new falsifying evidence','Try a different mechanism or restore last feasible checkpoint']}
    if len(signatures)>=3 and len(set(signatures[-3:]))==1:
        return {'action':'rediagnose','reason':'Repeated unresolved failure categories','failure_sets':signatures[-3:]}
    return {'action':'bounded_experiment','reason':'No categorical stagnation detected; scalar progress still needs review'}


def stage_loss(samples, minimum_families=5):
    """Empirical same-path loss envelope, not a calibrated confidence interval.
Leave out entire candidate families during validation. Do not mix global WNS.
"""
    required={'family','corner','path_key','early_slack_ns','late_slack_ns','candidate'}
    seen=set();groups=defaultdict(list)
    for row in samples:
        if set(row)!=required:raise ValueError('Incomplete same-path sample')
        identity=(row['candidate'],row['corner'],row['path_key'])
        if identity in seen:raise ValueError('Duplicate prediction sample')
        seen.add(identity)
        loss=finite(row['early_slack_ns'])-finite(row['late_slack_ns'])
        groups[(row['corner'],row['path_key'])].append((row['family'],loss))
    out=[]
    for (corner,path),rows in groups.items():
        families={f for f,_ in rows};losses=[v for _,v in rows]
        row={'corner':corner,'path_key':path,'samples':len(rows),'families':len(families),
             'loss_envelope_ns':None,'validation':[],'confidence':'unknown'}
        if len(families)>=minimum_families:
            row['loss_envelope_ns']=[min(losses),max(losses)]
            row['confidence']='empirical range only; extrapolation unqualified'
            for heldout in sorted(families):
                training=[v for f,v in rows if f!=heldout]
                test=[v for f,v in rows if f==heldout]
                row['validation'].append({'heldout_family':heldout,'train_n':len(training),'test_n':len(test),
                    'covered':sum(min(training)<=v<=max(training) for v in test)})
        out.append(row)
    return out
