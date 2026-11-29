"""Backend-independent bounded campaign steps, with persistent observations.
Execution backends must independently enforce resource/isolation authorization.
"""
import json
from .diagnostics import objectives
from .planner import review
from .reasoning import stagnation

class Controller:
    def __init__(self,ledger,backend,limits,evidence_ids):
        self.ledger,self.backend,self.limits,self.evidence_ids=ledger,backend,limits,set(evidence_ids)
    def enqueue(self,proposal,category,verdict,backend_name='mock'):
        review(proposal,self.evidence_ids,category,verdict)
        return self.ledger.reserve(proposal,backend_name)
    def tick(self,eid):
        row=next(r for r in self.ledger.rows() if r['id']==eid)
        if row['state']=='queued':
            self.ledger.prepare_dispatch(eid,{'fingerprint':row['fingerprint'],'backend':row['backend']})
            try:remote_id=self.backend.submit(row)
            except Exception:
                # Outcome may be unknown after a POST; do not blindly retry.
                return {'action':'reconcile','state':'submitting'}
            self.ledger.transition(eid,'running',remote_id=remote_id)
            return {'action':'poll','remote_id':remote_id}
        if row['state']=='submitting':return {'action':'reconcile','state':'submitting'}
        if row['state']!='running':return {'action':'terminal','state':row['state']}
        result=self.backend.poll(row['remote_id'])
        if result.get('status') in ('queued','in_progress','running'):return {'action':'wait','state':'running'}
        if result.get('status')!='completed' or not result.get('evidence'):
            self.ledger.transition(eid,'failed',result={'status':'fail','reason':'Failed, missing or incomplete backend result'})
            return {'action':'diagnose','reason':'backend failure or missing evidence'}
        try:gates=objectives(result.get('observations',{}),self.limits)
        except (ValueError,TypeError,KeyError) as error:
            self.ledger.transition(eid,'failed',result={'status':'fail','reason':'Malformed objective evidence: '+str(error)})
            return {'action':'diagnose','reason':'malformed objective evidence'}
        hard=result.get('correctness') is True and result.get('immutable_constraints') is True
        self.ledger.event(eid,'objective-observation',{'gates':gates['gates'],'hard_gates':hard,'evidence':result['evidence']})
        accepted=hard and gates['feasible']
        report={'status':'pass' if accepted else 'fail','evidence':result['evidence'],
                'gates':gates['gates'],'correctness':result.get('correctness'),
                'immutable_constraints':result.get('immutable_constraints'),'physical_qualified':False}
        self.ledger.transition(eid,'completed' if accepted else 'failed',result=report)
        history=[json.loads(r[0]) for r in self.ledger.db.execute("SELECT data FROM events WHERE kind='objective-observation' ORDER BY seq")]
        decision=stagnation(history)
        self.ledger.event(eid,'recovery-decision',decision)
        return {'action':'independent_promotion_review' if accepted else decision['action'],
                'decision':decision,'result':report}
