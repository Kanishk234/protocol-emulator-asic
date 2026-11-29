"""Synthetic typed failure observations; limits are fixture assumptions, not foundry policy."""
from pdforge.core.reasoning import triage

FIXTURES=[
 ('placement','design__instance__unplaced__count',5,'count','max',0,'placement'),
 ('congestion','route__overflow',35,'count','max',0,'global_route'),
 ('routing','design__critical_disconnected_pin__count',2,'count','max',0,'detailed_route'),
 ('cts','clock__skew__worst_setup',.8,'ns','max',.2,'cts'),
 ('setup','timing__setup__ws',-.2,'ns','min',0,'extracted'),
 ('hold','timing__hold__ws',-.1,'ns','min',.05,'cts'),
 ('electrical','design__max_slew_violation__count',2,'count','max',0,'global_route'),
 ('antenna','antenna__violating__nets',3,'count','max',0,'detailed_route'),
 ('drc','route__drc_errors',4,'count','max',0,'detailed_route'),
 ('lvs','design__lvs_error__count',1,'count','max',0,'extracted'),
 ('pdn','ir__drop__worst',.08,'V','max',.05,'placement'),
 ('area','design__instance__area',1200,'um2','max',1000,'synthesis'),
 ('utilization','design__instance__utilization',.82,'ratio','max',.62,'placement')]

def evaluate():
    rows=[]
    for cat,key,value,unit,direction,limit,stage in FIXTURES:
        obs=dict(category=cat,key=key,value=value,unit=unit,stage=stage,corner='fixture',
                 evidence={'path':'synthetic://'+cat,'line':1,'sha256':'f'*64})
        result=triage({'observations':[obs]},{key:dict(unit=unit,direction=direction,limit=limit)})
        detected=next(c for c in result['categories'] if c['category']==cat)['status']=='observed_failure'
        rows.append({'category':cat,'stage':stage,'detected':detected,'metric':key,'kind':'synthetic'})
    return {'cases':rows,'denominator':len(rows),'classified':sum(r['detected'] for r in rows),
            'scope':'Synthetic metric failure classification, not causal root-cause accuracy'}
