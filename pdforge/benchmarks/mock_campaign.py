"""Executable offline campaign example; fixtures are never physical evidence."""
import json
from pdforge.core.controller import Controller
from pdforge.core.ledger import Ledger,validate
from pdforge.adapters.backends import MockBackend


def run(scenario,database,max_steps=20):
    if type(max_steps) is not int or not 1<=max_steps<=20:raise ValueError('Bounded step count required')
    ledger=Ledger(database)
    try:
        if not ledger.db.execute('SELECT id FROM policy').fetchone():ledger.configure()
        backend=MockBackend();controller=Controller(ledger,backend,scenario['limits'],scenario['evidence_ids'])
        reports=[];steps=0
        for item in scenario['experiments']:
            fingerprint=validate(item['proposal'])
            old=next((r for r in ledger.rows() if r['fingerprint']==fingerprint),None)
            if old and old['backend']!='mock':raise ValueError('Cannot resume non-mock experiment with a mock backend')
            eid=old['id'] if old else controller.enqueue(item['proposal'],item['category'],item['review'])
            backend.receipts['mock-'+fingerprint]=item['result']
            while steps<max_steps:
                state=next(r['state'] for r in ledger.rows() if r['id']==eid)
                if state in ('completed','failed','abandoned'):break
                result=controller.tick(eid);steps+=1
                reports.append({'experiment_id':eid,**result})
                if result['action'] in ('reconcile','rediagnose','wait'):
                    return {'scope':'mock only','steps':steps,'reports':reports,'resume_required':True,'physical_qualified':False}
            if steps>=max_steps:break
        return {'scope':'mock only','steps':steps,'reports':reports,'experiments':ledger.rows(),'physical_qualified':False}
    finally:ledger.db.close()
