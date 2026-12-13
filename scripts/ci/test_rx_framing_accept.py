"""Acceptance must reject a changed native graph even with matching receipt text."""
import json
import pytest
from phase4_coverage import ROOT,sha
from phase4_rx_framing_accept import main
from formal_rx_framing_state import prepare


def test_forged_native_snapshot_cannot_reuse_unchanged_source_receipts(tmp_path):
    artifacts=tmp_path/'artifact';artifacts.mkdir();prepare(artifacts/'native')
    names={'src/trw_pin_rx.v','src/trw_defs.vh','scripts/formal_rx_framing_state.py',
        'scripts/formal_channels.py','scripts/formal_i2c_prefix_composition.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        '.github/workflows/rx-framing-state.yaml'}
    inputs=dict(source_sha256={n:sha(ROOT/n) for n in names},native_functional_text_unchanged=True)
    for name in ['inputs.json','result.json']:(artifacts/name).write_text(json.dumps(inputs))
    p=artifacts/'native/trw_pin_rx.v';p.write_text(p.read_text().replace("fw <= 16'h0000;", "fw <= 16'h8000;",1))
    output=tmp_path/'accepted.json';output.write_text('{"stale":true}')
    with pytest.raises(ValueError,match='Generated graph differs: trw_pin_rx.v'):main(artifacts,output)
    assert not output.exists()
