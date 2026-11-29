"""Native artifact contract fixtures; real ingestion is recorded separately in scratch."""
import json
from pathlib import Path
import tempfile
import unittest
from pdforge.core.autonomy import RecoveryGate
from pdforge.core.evidence import sha,digest
from pdforge.core.ledger import Ledger
from pdforge.benchmarks.replay import proposal


class NativeRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.root=Path(self.t.name)
        self.ledger=Ledger(self.root/'ledger.sqlite');self.ledger.configure();self.addCleanup(self.ledger.db.close)
        self.gate=RecoveryGate(self.ledger)
        self.limits={'setup':dict(unit='ns',direction='min',limit=0),'hold':dict(unit='ns',direction='min',limit=.05)}
    def result(self,index,setup=-1,hold=.1,failed=False):
        p=proposal(index=index,mechanism='native execution');p['family']='native-contract-fixture'
        p['patch_hash']=digest({'job':index});eid=self.ledger.reserve(p,'native')
        self.ledger.transition(eid,'submitting');self.ledger.transition(eid,'running')
        out=self.root/str(index);out.mkdir()
        (out/'native_metrics.json').write_text(json.dumps({'setup':setup,'hold':hold},indent=2))
        native=dict(job_identity=p['patch_hash'],execution_status='failed' if failed else 'completed',official_signoff=False,
                    stage='global_route',files={'native_metrics.json':sha(out/'native_metrics.json')},failure={'reason':'contract failure'} if failed else None)
        (out/'physical_result.json').write_text(json.dumps(native))
        if failed:
            self.ledger.transition(eid,'failed',result={'status':'fail','remote':'failure'})
            self.ledger.event(eid,'physical-failure-evidence',{'evidence':sha(out/'physical_result.json')})
        else:self.ledger.transition(eid,'completed',result={'status':'pass','evidence':sha(out/'physical_result.json')})
        self.gate.bind(eid,'case','physical-family','mechanism',p['patch_hash'])
        return eid,out
    def test_successful_execution_with_failing_objectives_counts_as_failure(self):
        for i in (1,2):
            eid,out=self.result(i)
            observed=self.gate.observe(eid,out,self.limits)
            self.assertEqual(observed['kind'],'measured_objectives_fail')
        self.assertEqual(self.gate.decision('case','physical-family','mechanism')['action'],'rediagnose')
        self.assertEqual([r['state'] for r in self.ledger.rows()],['completed','completed'])
    def test_no_double_count_and_tampered_metrics_rejected(self):
        eid,out=self.result(1)
        first=self.gate.observe(eid,out,self.limits)
        self.assertEqual(self.gate.observe(eid,out,self.limits),first)
        self.assertEqual(self.ledger.db.execute('SELECT COUNT(*) FROM autonomy_observations').fetchone()[0],1)
        (out/'native_metrics.json').write_text('{}')
        with self.assertRaises(ValueError):self.gate.observe(eid,out,self.limits)
    def test_infrastructure_failure_not_reported_as_physical_closure(self):
        eid,out=self.result(1,failed=True)
        self.assertEqual(self.gate.observe(eid,out,self.limits)['kind'],'native_command_failure')
        self.assertEqual(self.gate.decision('case','physical-family','mechanism')['action'],'diagnose_infrastructure')
    def test_cumulative_corner_metrics_do_not_prove_current_stage(self):
        eid,out=self.result(1)
        # A cumulative inherited key cannot establish a current-stage gate.
        key='timing__setup__ws__corner:nom_fast_1p32V_m40C'
        metrics=out/'native_metrics.json';metrics.write_text(json.dumps({key:10}))
        result=out/'physical_result.json';native=json.loads(result.read_text())
        native['files']['native_metrics.json']=sha(metrics);result.write_text(json.dumps(native))
        self.ledger.db.execute('UPDATE experiments SET result=? WHERE id=?',
            (json.dumps({'status':'pass','evidence':sha(result)}),eid))
        limit={key:dict(unit='ns',direction='min',limit=0)}
        self.assertEqual(self.gate.observe(eid,out,limit)['gates'][key],'unknown')
    def test_collateral_oscillation_and_reviewed_family_block(self):
        for i in range(3):
            eid,out=self.result(i,setup=-1 if i%2 else 1,hold=.1 if i%2 else -.1)
            self.gate.observe(eid,out,self.limits)
        self.assertEqual(self.gate.decision('case','physical-family','different mechanism')['action'],'family_blocked')
        old=[json.loads(r[0])['result_sha256'] for r in self.ledger.db.execute('SELECT data FROM autonomy_observations')]
        with self.assertRaises(ValueError):self.gate.reset_family('physical-family',old,'a'*64)
        self.gate.reset_family('physical-family',['b'*64],'a'*64)
        self.assertEqual(self.gate.decision('case','physical-family','mechanism')['action'],'collect_baseline_evidence')
