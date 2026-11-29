from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
from pdforge.core.ledger import Ledger
from pdforge.core.executor import supervise
from pdforge.benchmarks.replay import proposal

class LimitTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.r=Path(self.t.name)
    def test_measured_overrun_stops_future_admission(self):
        l=Ledger(self.r/'l.sqlite');self.addCleanup(l.db.close);l.configure();eid=l.reserve(proposal())
        self.assertFalse(l.record_usage(eid,{'cpu_s':2})['within_reservation'])
        l.transition(eid,'abandoned')
        with self.assertRaisesRegex(ValueError,'measured budget overrun'):l.reserve(proposal(index=1))
    def test_experiment_count_cap(self):
        l=Ledger(self.r/'l.sqlite');self.addCleanup(l.db.close)
        caps=dict(wall_s=43200,cpu_s=43200,disk_bytes=10000000000,remote_minutes=720,agent_tokens=100000,full_flows=2,spend_usd=5,concurrency=1,experiments=1)
        l.configure(caps);eid=l.reserve(proposal());l.transition(eid,'abandoned')
        with self.assertRaisesRegex(ValueError,'Experiment count budget'):l.reserve(proposal(index=1))
    def test_disk_runtime_cap(self):
        r=supervise([sys.executable,'-c','from pathlib import Path; import time; Path("big").write_bytes(b"x"*4000); time.sleep(5)'],
                    self.r,2,1,file_limit_bytes=10000,disk_limit_bytes=1024)
        self.assertEqual(r['status'],'disk_exhausted')
    def test_zero_cap_can_disable_full_flows(self):
        l=Ledger(self.r/'l.sqlite');self.addCleanup(l.db.close)
        caps=dict(wall_s=43200,cpu_s=43200,disk_bytes=10000000000,remote_minutes=720,agent_tokens=100000,full_flows=0,spend_usd=5,concurrency=1,experiments=20)
        l.configure(caps);p=proposal();p['cost']['full_flows']=1
        with self.assertRaisesRegex(ValueError,'Budget exhausted'):l.reserve(p,expensive=True)
