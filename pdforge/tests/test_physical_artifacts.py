"""Transport contract tests; fixture success is not EDA/physical qualification."""
import hashlib,json,shutil,tempfile,unittest,uuid,zipfile
from pathlib import Path
from pdforge.adapters.physical_artifacts import ingest,inspect,verify_files,compact
from pdforge.core.evidence import ROOT,sha
from pdforge.core.ledger import Ledger
from pdforge.benchmarks.replay import proposal

class PhysicalArtifactTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'pdforge/.local');self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name);self.run='fixture-'+uuid.uuid4().hex
  self.destination=ROOT/'pdforge/.local'/('physical-artifact-'+self.run)
  self.archive=Path(str(self.destination)+'.zip')
  self.addCleanup(lambda:shutil.rmtree(self.destination,ignore_errors=True));self.addCleanup(lambda:self.archive.unlink(missing_ok=True))
  self.files={'clean/obsolete.odb':b'large redundant database fixture','native_metrics.json':b'{"count":0}'}
  self.result={'files':{k:hashlib.sha256(v).hexdigest() for k,v in self.files.items()},'execution_status':'completed'}
  with zipfile.ZipFile(self.archive,'w') as z:
   for name,data in self.files.items():z.writestr(name,data)
   z.writestr('physical_result.json',json.dumps(self.result))
  self.ledger=Ledger(self.root/'ledger.sqlite');self.ledger.configure(disk_mode='concurrent-retained');self.addCleanup(self.ledger.db.close)
  self.eid=self.ledger.reserve(proposal());self.ledger.transition(self.eid,'submitting');self.ledger.transition(self.eid,'running',remote_id=self.run)
  self.ledger.event(self.eid,'physical-artifact-download',{'path':str(self.archive),'sha256':sha(self.archive),'metadata':{'digest':'sha256:'+sha(self.archive)}})
 def test_resumable_extraction_never_overwrites_changed_files(self):
  a=ingest(self.archive,self.destination);self.assertEqual(a['newly_extracted_files'],3)
  self.assertEqual(ingest(self.archive,self.destination)['newly_extracted_files'],0)
  (self.destination/'native_metrics.json').write_text('changed')
  with self.assertRaises(ValueError):ingest(self.archive,self.destination)
 def test_compaction_retains_verified_compressed_members_and_detects_tamper(self):
  ingest(self.archive,self.destination)
  evidence=sha(self.destination/'physical_result.json')
  self.ledger.transition(self.eid,'completed',result={'status':'pass','evidence':evidence})
  r=compact(self.ledger,self.eid,self.destination)
  self.assertEqual(r['removed_extracted_members'],1)
  self.assertFalse((self.destination/'clean/obsolete.odb').exists())
  self.assertTrue(verify_files(self.ledger,self.eid,self.destination,self.result)['compressed_fallback'])
  (self.destination/'native_metrics.json').write_text('changed')
  with self.assertRaises(ValueError):verify_files(self.ledger,self.eid,self.destination,self.result)
 def test_compressed_evidence_requires_exact_authenticated_digest(self):
  ingest(self.archive,self.destination);(self.destination/'clean/obsolete.odb').unlink()
  with self.archive.open('ab') as out:out.write(b'tamper')
  with self.assertRaises(ValueError):verify_files(self.ledger,self.eid,self.destination,self.result)
 def test_archive_budget_and_traversal_fail_before_extraction(self):
  with self.assertRaises(ValueError):inspect(self.archive,max_bytes=1)
  with zipfile.ZipFile(self.archive,'w') as z:z.writestr('../escape',b'x')
  with self.assertRaises(ValueError):ingest(self.archive,self.destination)
  self.assertFalse(self.destination.exists())
