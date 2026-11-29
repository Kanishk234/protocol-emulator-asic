from pathlib import Path
import tempfile
import unittest
from pdforge.core.evidence import ROOT
from pdforge.core.ledger import Ledger
from pdforge.benchmarks.replay import proposal

class ResourceLeaseTests(unittest.TestCase):
    def setUp(self):
        base=ROOT/'pdforge/.local';base.mkdir(exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(dir=base);self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.ledger=Ledger(self.root/'campaign.sqlite')
        self.addCleanup(self.ledger.db.close)
        self.caps=dict(wall_s=1000,cpu_s=1000,disk_bytes=10,remote_minutes=10,
                       agent_tokens=100,full_flows=1,spend_usd=1,concurrency=1,experiments=10)
    def create(self,index):
        p=proposal(index=index);p['cost']['disk_bytes']=9
        return self.ledger.reserve(p)
    def terminal(self,eid,status='completed'):
        self.ledger.transition(eid,'submitting');self.ledger.transition(eid,'running',remote_id='fixture-'+eid)
        self.ledger.transition(eid,status,result={'status':'pass' if status=='completed' else 'fail','evidence':'a'*64})
    def test_legacy_accounting_remains_cumulative(self):
        self.ledger.configure(self.caps)
        eid=self.create(0);self.terminal(eid)
        self.ledger.release_executor(eid,'a'*64)
        with self.assertRaisesRegex(ValueError,'disk_bytes'):self.create(1)
        with self.assertRaises(ValueError):self.ledger.configure(self.caps,disk_mode='concurrent-retained')
    def test_ephemeral_disk_released_and_retention_remeasured(self):
        self.ledger.configure(self.caps,disk_mode='concurrent-retained')
        eid=self.create(0);self.terminal(eid)
        artifact=self.root/'retained';artifact.write_bytes(b'x')
        self.ledger.release_executor(eid,'a'*64,[artifact])
        other=self.create(1);self.terminal(other,'failed')
        self.ledger.release_executor(other,'a'*64)
        artifact.write_bytes(b'xx')
        with self.assertRaisesRegex(ValueError,'disk_bytes'):self.create(2)
    def test_uncertain_executor_holds_concurrency(self):
        self.ledger.configure(self.caps,disk_mode='concurrent-retained')
        eid=self.create(0);self.ledger.prepare_dispatch(eid,{'token':'fixture'})
        self.ledger.transition(eid,'abandoned')
        with self.assertRaisesRegex(ValueError,'Concurrency'):self.create(1)
        with self.assertRaises(ValueError):self.ledger.release_executor(eid,'a'*64)
    def test_release_never_refunds_remote_compute(self):
        self.caps['remote_minutes']=1
        self.ledger.configure(self.caps,disk_mode='concurrent-retained')
        eid=self.create(0);self.terminal(eid,'failed')
        self.ledger.release_executor(eid,'a'*64)
        with self.assertRaisesRegex(ValueError,'remote_minutes'):self.create(1)
    def test_outside_retention_and_running_release_rejected(self):
        self.ledger.configure(self.caps,disk_mode='concurrent-retained')
        eid=self.create(0)
        with self.assertRaises(ValueError):self.ledger.release_executor(eid,'a'*64)
        self.terminal(eid)
        with self.assertRaises(ValueError):self.ledger.release_executor(eid,'a'*64,['/etc/passwd'])
