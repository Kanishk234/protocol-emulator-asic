import contextlib
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import uuid
import zipfile

from pdforge.core.evidence import ROOT, sha
from pdforge.physical_analysis import main, analyze_archive
from pdforge.tests.test_physical_analysis import DEF, SPEF


STA = '''Time units: ns
Startpoint: a (rising edge-triggered flip-flop)
Endpoint: b (rising edge-triggered flip-flop)
Path Group: clk
Path Type: max
 1 0.01 0.03 0.1 0.1 ^ a/X (BUF)
 wire (net)
 0.03 0.1 0.2 ^ b/A (SRAM)
 0.2 data arrival time
 0.1 data required time
 -0.1 slack (VIOLATED)
'''


class PhysicalCliTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def write(self, name, data):
        path = self.root / name
        path.write_text(data)
        return path

    def test_join_cli_returns_evidence_and_unknown_rc_pin_mapping(self):
        timing = self.write('timing.rpt', STA)
        layout = self.write('layout.def', DEF)
        spef = self.write('wire.spef', SPEF)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(['join', str(timing), '--def', str(layout), '--spef', str(spef),
                         '--stage', 'extracted', '--corner', 'slow'])
        result = json.loads(output.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(result['summary']['failing_paths'], 1)
        self.assertEqual(result['summary']['matched_data_nets'], 1)
        self.assertEqual(result['paths'][0]['physical_nets'][0]['wire_rc_analysis']['status'],
                         'ambiguous_or_missing_connection')
        self.assertFalse(result['physical_qualified'])

    def test_invalid_input_is_nonzero_json(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(['def', str(self.write('bad.def', 'invalid')), '--stage', 'placed'])
        self.assertEqual(code, 2)
        self.assertIn('error', json.loads(output.getvalue()))

    def test_archive_extraction_is_bounded_and_reproducible(self):
        archive = self.root / 'case.zip'
        with zipfile.ZipFile(archive, 'w') as bundle:
            bundle.writestr('run/58-openroad-stapostpnr/slow/max.rpt', STA)
            bundle.writestr('run/final/def/toy.def', DEF)
            bundle.writestr('run/final/spef/nom/toy.spef', SPEF)
            bundle.writestr('../ignored-outside', 'not selected or extracted')
        target = ROOT / 'pdforge/.local' / ('geometry-cli-test-' + str(uuid.uuid4()))
        self.addCleanup(lambda: shutil.rmtree(target, ignore_errors=True))
        result = analyze_archive(archive, sha(archive), 'slow', output_directory=target)
        self.assertEqual(result['summary']['matched_data_instances'], 2)
        self.assertTrue((target / 'analysis.json').is_file())
        self.assertFalse((target.parent / 'ignored-outside').exists())
        self.assertEqual(result['archive_provenance']['sha256'], sha(archive))
        with self.assertRaises(ValueError):
            analyze_archive(archive, '0'*64, 'slow')
        with self.assertRaises(ValueError):
            analyze_archive(archive, sha(archive), 'slow', output_directory=self.root / 'forbidden')


if __name__ == '__main__':
    unittest.main()
