"""Keep official failure parsing and configuration comparison fail-closed."""
from pathlib import Path
import sys

import pytest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts/ci'),str(ROOT/'tools')]
from phase4_official_gds_review import paths,normalize


def test_report_parser_preserves_negative_slack():
    text='Startpoint: start (flop)\nEndpoint: end (flop)\n -1.433854 slack (VIOLATED)\n'
    assert paths(text)==[dict(start='start',end='end',slack_ns=-1.433854)]


def test_missing_report_slack_is_not_a_pass():
    with pytest.raises(ValueError):paths('Startpoint: start\nEndpoint: end\n')


def test_path_normalization_does_not_hide_physical_policy():
    context=dict(DESIGN_DIR='/runner/design/src',PDK_ROOT='/runner/pdk')
    first=context|dict(CLOCK_PERIOD=20,GRT_RESIZER_SETUP_SLACK_MARGIN=0)
    changed=first|dict(GRT_RESIZER_SETUP_SLACK_MARGIN=2)
    assert normalize(first,context)!=normalize(changed,context)
