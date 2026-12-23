import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

import tripc
from tripsim.fabric import Fabric


@pytest.mark.parametrize("bindings,error", [
    ("connect L0.I0 <- HOST_IN tap require_delivery", "accepting every tag"),
    ("connect L0.I0 <- HOST_IN require_delivery tap", "accepting every tag"),
    ("connect L0.I0 <- HOST_IN require_delivery accept=DATA", "accepting every tag"),
    ("connect L0.I0 <- HOST_IN require_delivery\nconnect L0.I0 <- HOST_IN tap", "unique binding"),
    ("connect L0.I0 <- HOST_IN tap\nconnect L0.I0 <- HOST_IN require_delivery", "unique binding"),
])
def test_reject_delivery_contradictions(bindings, error):
    with pytest.raises(tripc.TrwError, match=error):
        tripc.compile_text(f"program demo\n{bindings}")


def test_cli_image_preserved_and_mixed_multicast(tmp_path):
    source = tmp_path / "demo.trw"
    output = tmp_path / "demo.json"
    program = ("program demo\nconnect L0.I0 <- HOST_IN require_delivery\n"
               "connect L1.I0 <- HOST_IN tap\n")
    source.write_text(program)
    tools = str(Path(__file__).resolve().parents[2])
    result = subprocess.run([sys.executable, "-m", "tripc", str(source), "-o", str(output)],
                            check=True, capture_output=True, text=True,
                            env={**os.environ, "PYTHONPATH": tools})
    image = json.loads(output.read_text())
    legacy, legacy_report = tripc.compile_text(program.replace(" require_delivery", ""))
    assert image == legacy
    assert "Required delivery bindings" in result.stdout
    assert "Required delivery bindings" not in legacy_report

    fabric = Fabric()
    producer = fabric.producer("HOST_IN")
    required = fabric.port("L0.I0")
    observer = fabric.port("L1.I0")
    for binding in image["connect"]:
        fabric.connect(*binding)

    producer.load(0, 1)
    fabric.commit()
    assert not producer.free()
    assert required.avail() and required.head() == (0, 1)
    required.take()
    assert not producer.free()  # A same-edge take does not create capacity.
    fabric.commit()
    assert producer.free()  # The slow observer doesn't block.
    producer.load(0, 2)
    fabric.commit()
    assert observer.dropped == 1
    assert required.dropped == 0
    assert required.avail() and required.head() == (0, 2)
    required.take()
    fabric.commit()
    assert required.takes == 2
