from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from pdforge.core.controller import Controller
from pdforge.core.ledger import Ledger,validate
from pdforge.core.diagnostics import INTERACTIONS
from pdforge.adapters.backends import MockBackend
from pdforge.benchmarks.replay import proposal

class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        self.l=Ledger(Path(self.t.name)/'l.sqlite');self.l.configure();self.addCleanup(self.l.db.close)
        self.b=MockBackend()
        self.c=Controller(self.l,self.b,{'setup':dict(unit='ns',direction='min',limit=0),'hold':dict(unit='ns',direction='min',limit=.05)},['fixture-setup'])
    def enqueue(self,index=0):
        p=proposal(index=index)
        v=dict(reviewer='fixture-independent',independent=True,proposal_fingerprint=validate(p),evidence=['fixture-setup'],
               correctness=True,physical_plausibility=True,cost_justified=True,collateral_checks=INTERACTIONS['setup'])
        return self.c.enqueue(p,'setup',v)
    def test_async_resume_and_collateral_rejection(self):
        eid=self.enqueue();r=self.c.tick(eid)
        self.assertEqual(self.c.tick(eid)['action'],'wait')
        self.b.receipts[r['remote_id']]=dict(status='completed',evidence='fixture',correctness=True,immutable_constraints=True,
            observations={'setup':dict(value=1,unit='ns',evidence='f'),'hold':dict(value=-.1,unit='ns',evidence='f')})
        restarted=Controller(self.l,self.b,self.c.limits,self.c.evidence_ids)
        result=restarted.tick(eid)
        self.assertEqual(result['result']['status'],'fail');self.assertEqual(self.l.rows()[0]['state'],'failed')
    def test_success_requires_promotion_review(self):
        eid=self.enqueue();r=self.c.tick(eid)
        self.b.receipts[r['remote_id']]=dict(status='completed',evidence='fixture',correctness=True,immutable_constraints=True,
            observations={'setup':dict(value=1,unit='ns',evidence='f'),'hold':dict(value=.1,unit='ns',evidence='f')})
        result=self.c.tick(eid);self.assertEqual(result['action'],'independent_promotion_review')
        self.assertFalse(result['result']['physical_qualified'])
    def test_missing_observation_fails(self):
        eid=self.enqueue();r=self.c.tick(eid)
        self.b.receipts[r['remote_id']]=dict(status='completed',evidence='fixture',correctness=True,immutable_constraints=True)
        self.assertEqual(self.c.tick(eid)['result']['status'],'fail')
    def test_offline_driver_resumes_without_duplicate_runs(self):
        import json
        from pdforge.core.evidence import ROOT
        from pdforge.benchmarks.mock_campaign import run
        case=json.loads((ROOT/'pdforge/examples/mock-campaign.json').read_text())
        db=Path(self.t.name)/'driver.sqlite'
        first=run(case,db);second=run(case,db)
        self.assertEqual(len(first['experiments']),2);self.assertEqual(second['steps'],0)
        self.assertEqual([r['state'] for r in first['experiments']],['failed','completed'])
        self.assertFalse(first['physical_qualified'])
    def test_missing_review_never_dispatches(self):
        with self.assertRaises(ValueError):self.c.enqueue(proposal(),'setup',{})
        self.assertEqual(self.l.rows(),[])
