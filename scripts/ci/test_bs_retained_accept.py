"""A modified native snapshot must not reuse genuine unchanged source receipts."""
import json
import pytest
from phase4_coverage import ROOT,sha
from phase4_bs_retained_accept import main
from formal_bs_retained_state import prepare


def test_changed_native_bitsync_snapshot_rejected(tmp_path):
    artifacts=tmp_path/'artifact';artifacts.mkdir();prepare(artifacts/'native')
    names={'src/trw_pin_bs.v','src/trw_defs.vh','src/trw_assert.vh','scripts/formal_bs_retained_state.py',
        'scripts/formal_channels.py','scripts/formal_i2c_prefix_composition.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py','.github/workflows/bs-retained-state.yaml'}
    inputs=dict(source_sha256={n:sha(ROOT/n) for n in names},native_functional_text_unchanged=True)
    for name in ['inputs.json','result.json']:(artifacts/name).write_text(json.dumps(inputs))
    p=artifacts/'native/trw_pin_bs.v';p.write_text(p.read_text().replace("wlen_o <= 5'd0;", "wlen_o <= 5'd17;",1))
    output=tmp_path/'accepted.json';output.write_text('{"stale":true}')
    with pytest.raises(ValueError,match='Generated graph differs: trw_pin_bs.v'):main(artifacts,output)
    assert not output.exists()
