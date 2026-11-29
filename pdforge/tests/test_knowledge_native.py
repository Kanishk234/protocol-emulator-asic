import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from pdforge.build_backend import build_wheel
from pdforge.core.evidence import PACKAGE_ROOT, sha
from pdforge.core.knowledge import Index, native_command, pinned_manifest

ENGINE='dcf36133a369abc8f3c5e5738cd4d82e4903c0e0'

class NativeKnowledgeTests(unittest.TestCase):
    def test_all_observed_native_commands_version_bound(self):
        data=json.loads((PACKAGE_ROOT/'knowledge/native_commands.json').read_text())
        self.assertEqual(len(data['commands']),17)
        for command,item in data['commands'].items():
            r=native_command(command,item['options'][:1],revision=ENGINE,diagnostic=True)
            self.assertTrue(r['available']);self.assertEqual(r['engine_revision'],ENGINE)
            self.assertEqual(r['native_evidence']['run_id'],46231368701)
        with self.assertRaises(ValueError):native_command('repair_timing',revision='latest')
        with self.assertRaises(ValueError):native_command('unsupported_route',revision=ENGINE)
    def test_unsupported_or_relaxing_flags_not_silently_admitted(self):
        with self.assertRaises(ValueError):native_command('repair_timing',['-imagined_new_flag'],revision=ENGINE)
        with self.assertRaises(ValueError):native_command('repair_timing',['-allow_setup_violations'],revision=ENGINE)
        r=native_command('global_route',['-allow_congestion'],revision=ENGINE,diagnostic=True)
        self.assertFalse(r['qualifying'])
    def test_manifest_has_pinned_authoritative_stage_coverage(self):
        records=pinned_manifest();self.assertGreaterEqual(len(records),32)
        names={Path(r['path']).name for r in records}
        self.assertTrue({'placement.md','detailed-routing.md','clock-tree.md','pdn.md','power-grid-analysis.md',
                         'antenna.md','parasitics.md','extraction.md','opendb.md','opensta-sdc.tcl',
                         'librelane-openroad.py','librelane-checkers.py'}.issubset(names))
        self.assertTrue(all(len(r['revision'])==40 and len(r['sha256'])==64 and r['license'] for r in records))
    def test_ranked_cited_context_and_exact_revision_filter(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/'old.txt';b=root/'pinned.txt'
            a.write_text('latest incompatible repair_timing\n')
            b.write_text('setup collateral must pass\nrepair_timing setup hold\nexact native scope\n')
            records=[dict(path=str(p),revision=rev,sha256=sha(p),url='https://example.org/reference',license='fixture')
                     for p,rev in [(a,'other'),(b,ENGINE)]]
            index=Index(root/'index.sqlite');self.addCleanup(index.db.close);index.ingest(records)
            result=index.search('repair_timing hold',revision=ENGINE,limit=3)
            self.assertEqual(len(result),1);self.assertEqual(result[0]['line'],2)
            self.assertIn('setup collateral',result[0]['context']);self.assertEqual(result[0]['revision'],ENGINE)
            self.assertEqual(result[0]['start_line'],1);self.assertEqual(result[0]['end_line'],3)
            b.write_text('tampered')
            with self.assertRaises(ValueError):index.search('repair_timing',revision=ENGINE)
    def test_wheel_contains_native_knowledge_and_verilog_fixtures(self):
        with tempfile.TemporaryDirectory() as d:
            name=build_wheel(d)
            with zipfile.ZipFile(Path(d)/name) as z:
                members=set(z.namelist())
                self.assertIn('pdforge/knowledge/native_commands.json',members)
                for source in (PACKAGE_ROOT/'benchmarks/inputs').glob('*.v'):
                    member='pdforge/'+str(source.relative_to(PACKAGE_ROOT))
                    self.assertIn(member,members)
                    self.assertEqual(hashlib.sha256(z.read(member)).hexdigest(),sha(source))
                self.assertFalse(any('/.local/' in n for n in members))
