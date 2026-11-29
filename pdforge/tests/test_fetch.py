import hashlib
from pathlib import Path
import tempfile
import unittest
from pdforge.core.evidence import ROOT
from pdforge.core.knowledge import fetch

class FetchTests(unittest.TestCase):
    def setUp(self):
        base=ROOT/'pdforge/.local/references';base.mkdir(parents=True,exist_ok=True)
        self.t=tempfile.TemporaryDirectory(dir=base);self.addCleanup(self.t.cleanup)
        self.path=Path(self.t.name)/'source.txt'
        self.item=dict(path=str(self.path.relative_to(ROOT)),revision='a'*40,
                       url='https://raw.githubusercontent.com/owner/repo/'+'a'*40+'/doc',
                       sha256=hashlib.sha256(b'pinned').hexdigest(),license='fixture')
    def test_default_offline_and_host_rejection(self):
        with self.assertRaises(PermissionError):fetch([self.item])
        with self.assertRaises(ValueError):fetch([{**self.item,'url':'https://localhost/secrets'}],authorized=True)
    def test_cached_hash_checked_and_preserved(self):
        self.path.write_bytes(b'pinned')
        self.assertTrue(fetch([self.item])['references'][0]['cached'])
        self.path.write_bytes(b'changed')
        with self.assertRaises(ValueError):fetch([self.item],authorized=True)
        self.assertEqual(self.path.read_bytes(),b'changed')
