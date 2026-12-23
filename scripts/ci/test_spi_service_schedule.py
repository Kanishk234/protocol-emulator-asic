"""CLI controls for the declared SPI schedule screen."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

CHECKER = Path(__file__).resolve().parents[1] / "check_spi_service_schedule.py"


@pytest.mark.parametrize("fault, diagnostic", [
    (None, "numeric screen"),
    ("abort", "partial-byte abort"),
    ("short_setup", "setup"),
    ("short_phase", "high and 7"),
    ("short_tail", "tail or gap"),
    ("short_gap", "tail or gap"),
    ("overlap", "overlaps"),
    ("stall", "continuous HOST_OUT"),
])
def test_schedule(tmp_path, fault, diagnostic):
    first = dict(publication=0, first_sample=8, phases=[2] * 15, tail=5, gap=5,
                 complete=True, partial_abort=False)
    next_byte = dict(first, publication=48, first_sample=56)
    schedule = dict(continuous_host_out_drain=True, bytes=[first, next_byte])
    if fault == "abort":
        first.update(complete=False, partial_abort=True)
    elif fault == "short_setup":
        first["first_sample"] = 7
    elif fault == "short_phase":
        first["phases"][0] = 1
    elif fault == "short_tail":
        first["tail"] = 4
    elif fault == "short_gap":
        first["gap"] = 4
    elif fault == "overlap":
        next_byte.update(publication=47, first_sample=55)
    elif fault == "stall":
        schedule["continuous_host_out_drain"] = False
    path = tmp_path / "schedule.json"
    path.write_text(json.dumps(schedule))
    result = subprocess.run([sys.executable, str(CHECKER), str(path)],
                            capture_output=True, text=True, check=False)
    assert result.returncode == int(fault is not None)
    assert diagnostic in result.stdout + result.stderr
