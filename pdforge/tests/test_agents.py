import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from pdforge.adapters.agents import prepare,diagnose
from pdforge.core.ledger import Ledger

class AgentTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.root=Path(self.t.name)
        root_patch=patch('pdforge.adapters.agents.ROOT',self.root)
        root_patch.start();self.addCleanup(root_patch.stop)
        self.l=Ledger(self.root/'l.sqlite');self.l.configure();self.addCleanup(self.l.db.close)
        self.evidence={'e':{'case':'synthetic'}}
        self.cap=dict(available=True,path='/fixture/codex',version='fixture',help_sha256='a'*64)
    def invoke(self,status='completed',tool=False):
        def mock_supervise(argv,cwd,*args,**kwargs):
            self.addCleanup(lambda:shutil.rmtree(cwd,ignore_errors=True))
            self.assertEqual(kwargs['environment']['CODEX_HOME'],str(cwd/'codex-home'))
            self.assertIn('shell_tool',argv);self.assertIn('apps',argv)
            final=Path(argv[argv.index('-o')+1]);final.write_text(json.dumps(dict(category='electrical',evidence_ids=['e'],hypotheses=['test'],unknowns=['test'])))
            event={'type':'turn.completed','usage':{'input_tokens':100,'output_tokens':20}}
            if tool:event={'type':'item.completed','item':{'type':'command_execution'}}
            return dict(status=status,exit_code=0 if status=='completed' else 1,wall_s=.1,cpu_s=.1,log=json.dumps(event))
        with patch.dict(os.environ,{'CODEX_HOME':str(self.root)}),patch('pdforge.adapters.agents.capabilities',return_value=self.cap):
            p=prepare(self.evidence);eid=self.l.reserve(p,'mock')
            with patch('pdforge.adapters.agents.supervise',side_effect=mock_supervise):
                return eid,diagnose(self.l,eid,self.evidence,authorized=True)
    def test_chip_data_cannot_reach_network_agent(self):
        with patch('pdforge.adapters.agents.capabilities') as capability:
            with self.assertRaisesRegex(ValueError,'registered public synthetic'):prepare({'private-report':{'path':'design.odb'}})
            capability.assert_not_called()
    def test_structured_result_and_isolation(self):
        eid,r=self.invoke();self.assertEqual(r['category'],'electrical');self.assertEqual(self.l.rows()[0]['state'],'completed')
    def test_nonzero_exit_never_accepted_even_with_output(self):
        with self.assertRaises(ValueError):self.invoke('failed')
        self.assertEqual(self.l.rows()[0]['state'],'failed')
    def test_unexpected_tool_call_rejected(self):
        with self.assertRaises(ValueError):self.invoke(tool=True)
        self.assertEqual(self.l.rows()[0]['state'],'failed')
