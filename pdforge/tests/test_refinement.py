import tempfile,unittest
from pathlib import Path
from pdforge.core.refinement import prove

class BufferRefinementTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.root=Path(self.t.name)
  self.lib=self.root/'cells.lib';self.lib.write_text('library(test) { cell(BUF) { pin(A) { direction: input; } pin(X) { direction: output; function: "A"; } } }')
  self.before=self.root/'before.tsv';self.after=self.root/'after.tsv'
  self.base='C\td\tDRIVER\tCORE\nP\td\tX\tOUTPUT\tSIGNAL\tn\nC\tq\tFLOP\tCORE\nP\tq\tD\tINPUT\tSIGNAL\tn\nB\tout\tOUTPUT\tSIGNAL\tn\n'
  self.changed=self.base.replace('P\tq\tD\tINPUT\tSIGNAL\tn\n','P\tq\tD\tINPUT\tSIGNAL\tnb\n')+'C\tb\tBUF\tCORE\nP\tb\tA\tINPUT\tSIGNAL\tn\nP\tb\tX\tOUTPUT\tSIGNAL\tnb\n'
  self.before.write_text(self.base);self.after.write_text(self.changed)
 def test_identity_buffer_preserves_all_original_topology(self):
  self.assertEqual(prove(self.before,self.after,[self.lib])['status'],'pass')
 def test_actual_liberty_quoted_directions_are_supported(self):
  self.lib.write_text(self.lib.read_text().replace('direction: input','direction: "input"').replace('direction: output','direction: "output"'))
  self.assertEqual(prove(self.before,self.after,[self.lib])['status'],'pass')
 def test_inverter_or_wrong_function_is_rejected(self):
  self.lib.write_text(self.lib.read_text().replace('"A"','"!A"'))
  with self.assertRaises(ValueError):prove(self.before,self.after,[self.lib])
 def test_wrong_original_connection_or_master_is_rejected(self):
  for changed in [self.changed.replace('SIGNAL\tnb\n','SIGNAL\twrong\n',1),self.changed.replace('C\tq\tFLOP','C\tq\tOTHER')]:
   self.after.write_text(changed)
   with self.assertRaises(ValueError):prove(self.before,self.after,[self.lib])
 def test_buffer_cycle_and_unclassified_load_are_rejected(self):
  self.after.write_text(self.changed.replace('P\tb\tA\tINPUT\tSIGNAL\tn\n','P\tb\tA\tINPUT\tSIGNAL\tnb\n'))
  with self.assertRaises(ValueError):prove(self.before,self.after,[self.lib])
 def test_cross_corner_function_disagreement_is_rejected(self):
  other=self.root/'bad-corner.lib';other.write_text(self.lib.read_text().replace('"A"','"!A"'))
  with self.assertRaises(ValueError):prove(self.before,self.after,[self.lib,other])
