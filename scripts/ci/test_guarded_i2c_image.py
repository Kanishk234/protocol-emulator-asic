"""Use the public compiler/checker entry points for activation controls."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("personality, mutate, expected", [
    ("i2c_target_eeprom_guard", False, 0),
    ("i2c_target_eeprom", False, 1),
    ("i2c_target_eeprom_guard", True, 1),
])
def test_guarded_image_gate(tmp_path, personality, mutate, expected):
    path = tmp_path / "image.json"
    subprocess.run([sys.executable, "-m", "tripc", str(ROOT / "programs" / f"{personality}.trw"),
                    "-o", str(path)], check=True, env={**os.environ, "PYTHONPATH": str(ROOT / "tools")})
    if mutate:
        data = json.loads(path.read_text())
        data["lanes"].pop("L1")
        path.write_text(json.dumps(data))
    result = subprocess.run([sys.executable, str(ROOT / "scripts/check_guarded_i2c_image.py"),
                             str(path)], capture_output=True, text=True, check=False)
    assert result.returncode == expected, result.stderr
