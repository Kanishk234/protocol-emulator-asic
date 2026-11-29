import shutil
from pathlib import Path
import tempfile
import unittest
import uuid
from pdforge.core.evidence import ROOT,snapshot
from pdforge.core.stages import admit,single_change,checkpoint_manifest,validate_checkpoint

class StageTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.r=Path(self.t.name)
    def test_synthesis_requires_correctness(self):
        with self.assertRaises(ValueError):admit('synthesis',{},'a')
        receipts={s:dict(status='pass',input_identity='a',evidence='r') for s in ('static','functional','formal')}
        self.assertTrue(admit('synthesis',receipts,'a')['admitted'])
        with self.assertRaises(ValueError):admit('synthesis',receipts,'changed')
    def test_corner_missing_stops_ladder(self):
        r={'global_route':dict(status='pass',input_identity='a',evidence='r',corners={'slow':{'setup':'pass','hold':'unknown'}})}
        with self.assertRaises(ValueError):admit('detailed_route',r,'a',['slow'])
    def test_single_change_is_isolated(self):
        (self.r/'design.v').write_text('old');before=snapshot(self.r,['design.v'])
        (ROOT/'pdforge/.local').mkdir(exist_ok=True)
        out=ROOT/'pdforge/.local'/str(uuid.uuid4());self.addCleanup(lambda:shutil.rmtree(out,ignore_errors=True))
        r=single_change(self.r,before,out,dict(path='design.v',before_sha256=before['design.v'],content='new',mechanism='fixture'))
        self.assertEqual(r['changed_paths'],['design.v']);self.assertEqual((self.r/'design.v').read_text(),'old')
    def test_checkpoint_tamper_and_dependencies(self):
        a=self.r/'a';b=self.r/'b';a.mkdir();b.mkdir()
        for d in (a,b):(d/'state.odb').write_text('synthetic-state')
        deps={k:'pinned' for k in ['input_hash','config_hash','tool_hash','pdk_hash','sdc_hash','corners','seed','state_hash','stage']}
        ca=checkpoint_manifest(a,['state.odb'],deps,'mock');cb=checkpoint_manifest(b,['state.odb'],deps,'mock')
        self.assertEqual(validate_checkpoint(ca,cb)['scope'],'mock')
        (b/'state.odb').write_text('tamper')
        with self.assertRaises(ValueError):validate_checkpoint(ca,cb)
        with self.assertRaises(ValueError):checkpoint_manifest(a,['state.odb'],{},'native')
