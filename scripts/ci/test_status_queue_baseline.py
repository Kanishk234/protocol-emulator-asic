"""The failing proof control must survive later production RTL changes."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from formal_status_queue import BASELINE, verified_sources


def test_immutable_control_produces_the_original_reviewed_pair():
    baseline, candidate = verified_sources(BASELINE)
    assert baseline == BASELINE.read_bytes()
    assert baseline != candidate
    assert b'st_wait_data' in candidate


def test_corrupt_control_is_rejected(tmp_path):
    bad = tmp_path/'baseline.v'
    bad.write_bytes(BASELINE.read_bytes()+b'\n')
    with pytest.raises(ValueError, match='Unexpected BITSYNC'):
        verified_sources(bad)
