"""The status-exclusion reviewer rejects altered native snapshots."""
import json
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from formal_channels import ROOT, sha
from formal_bs_status_exclusion import prepare
from phase4_bs_status_exclusion_accept import EXPECTED_SOURCES, main


def test_changed_native_snapshot_is_rejected(tmp_path):
    artifacts = tmp_path / 'artifact'
    native = artifacts / 'native'
    prepare(native)
    inputs = dict(source_sha256={name: sha(ROOT / name) for name in EXPECTED_SOURCES},
        ci_run='test-run', source_revision='test-revision', accepted=False,
        native_functional_text_unchanged=True,
        property='st_third (simultaneous readback, sync and refused-listen status events) '
                 'is unreachable after reset under arbitrary static native configuration '
                 'and arbitrary operational inputs')
    (artifacts / 'inputs.json').write_text(json.dumps(inputs))
    (artifacts / 'result.json').write_text(json.dumps(inputs))
    path = native / 'trw_pin_bs.v'
    path.write_text(path.read_text().replace('assert(!st_third);', 'assert(st_third);', 1))
    output = tmp_path / 'accepted.json'
    output.write_text('{"stale": true}')
    with pytest.raises(ValueError, match='Generated native graph differs'):
        main(artifacts, output)
    assert not output.exists()
