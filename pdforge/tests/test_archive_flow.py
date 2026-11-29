import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from pdforge.adapters.archive_flow import unpack_inputs
from pdforge.adapters.physical import validate_job,archive_probe_job,proposal
from pdforge.adapters.stage_audit import native_state_metrics
from pdforge.core.evidence import ROOT,load,sha

class ArchiveFlowTests(unittest.TestCase):
    def test_reviewed_registry_immutable_and_overlay_bound(self):
        entry=load(ROOT/'pdforge/profiles/tripwire/archives.json')['tripwire-se0']
        j=archive_probe_job();j.update(kind='archive_flow',stage='global_route',archive=entry,qualify_resume=False)
        j['resources'].update(wall_s=5400,cpu_s=10800,threads=2)
        validate_job(j)
        self.assertEqual(proposal(j)['cost']['remote_minutes'],90)
        j['archive']['baseline_inputs']['src/config.json']='0'*64
        with self.assertRaises(ValueError):validate_job(j)
    def test_selective_archive_checks_content_and_ignores_extra_outputs(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);archive=root/'source.zip'
            inputs={'src/unit.v':'module unit; endmodule\n','src/config_merged.json':'{}'}
            hashes={k:hashlib.sha256(v.encode()).hexdigest() for k,v in inputs.items()}
            receipt=json.dumps({'source_revision':'a'*40,'candidate_inputs':{'src/unit.v':hashes['src/unit.v']}})
            with zipfile.ZipFile(archive,'w') as z:
                for k,v in inputs.items():z.writestr(k,v)
                z.writestr('trial_inputs.json',receipt)
                z.writestr('runs/unused.odb','irrelevant')
            entry={'sha256':sha(archive),'source_revision':'a'*40,'baseline_inputs':{'src/unit.v':hashes['src/unit.v']},
                   'audit_helpers':{},'merged_config_sha256':hashes['src/config_merged.json'],
                   'input_manifest_sha256':hashlib.sha256(receipt.encode()).hexdigest()}
            unpack_inputs(archive,entry,root/'copy')
            self.assertFalse((root/'copy/runs').exists())
            entry['baseline_inputs']['src/unit.v']='0'*64
            with self.assertRaises(ValueError):unpack_inputs(archive,entry,root/'bad')
    def test_native_unbounded_sentinels_cannot_pass_margin_gate(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'metrics.json';p.write_text('{"timing__setup__ws":1e30,"timing__hold__ws":Infinity,"design__instance__count":5}')
            data,unknown=native_state_metrics(p)
            self.assertIsNone(data['timing__setup__ws']);self.assertIsNone(data['timing__hold__ws'])
            self.assertEqual(len(unknown),2);self.assertEqual(data['design__instance__count'],5)
