"""Coverage mapping refuses an unaccepted proof receipt."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from phase4_bs_status_coverage_review import main


def test_unaccepted_proof_cannot_explain_coverage(tmp_path):
    proof = tmp_path / 'proof.json'
    proof.write_text(json.dumps(dict(accepted=False, phase4_gate_complete=False)))
    output = tmp_path / 'mapping.json'
    output.write_text('{"stale": true}')
    with pytest.raises(ValueError, match='Missing independently accepted scoped proof'):
        main(tmp_path, tmp_path, tmp_path, proof, output)
    assert not output.exists()
