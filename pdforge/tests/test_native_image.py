from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from pdforge.adapters.native_image import NativeImage
from pdforge.benchmarks.native_recovery import run
from pdforge.core.evidence import ROOT

class NativeImageBoundaryTests(unittest.TestCase):
    def test_runtime_outside_owned_scratch_rejected(self):
        with self.assertRaises(ValueError):NativeImage('/tmp/not-the-runtime')
    def test_arbitrary_native_entrypoint_rejected_before_execution(self):
        runtime=object.__new__(NativeImage)
        with self.assertRaises(ValueError):runtime.command(ROOT/'pdforge/.local',['bash','-c','anything'])
    def test_native_operation_outside_owned_scratch_rejected(self):
        runtime=object.__new__(NativeImage)
        with self.assertRaises(ValueError):runtime.command(ROOT/'src',['openroad','-version'])
    def test_fault_benchmark_requires_explicit_native_authorization(self):
        with self.assertRaises(PermissionError):run('placement','missing','missing')
    def test_nonzero_command_keeps_inner_cpu_measurement(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'pdforge/.local') as d:
            runtime=object.__new__(NativeImage);runtime.bwrap=Path('/unused');runtime.root=Path('/unused')
            runtime.environment={'PATH':'/unused'};runtime.provenance={}
            def failed(*args,**kwargs):
                (Path(d)/'native.usage').write_text('Command exited with non-zero status 1\n7.00 0.25 8.0 1234\n')
                return {'status':'failed','exit_code':1,'cpu_s':.001}
            with patch('pdforge.adapters.native_image.supervise',failed):
                r=runtime.command(d,['openroad','-version'])
            self.assertEqual(r['status'],'failed');self.assertEqual(r['cpu_s'],7.25)
