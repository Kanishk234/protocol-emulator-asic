"""Control-policy unit tests, separate from live simulator ledgers."""
import pytest
from latency_phase2_score import check_control


@pytest.mark.parametrize("name", ["p1-000", "short-111", "stress22-010", "active0-111"])
def test_clean_control_rejects_any_loss(name):
    check_control(name, [])
    with pytest.raises(AssertionError, match="unexpected capture loss"):
        check_control(name, [129])


@pytest.mark.parametrize("name", ["stress23-000", "stress25-010", "stress35-111", "stress70-111"])
def test_frozen_overload_cannot_be_clean(name):
    check_control(name, [129])
    with pytest.raises(AssertionError, match="required overload control did not reject"):
        check_control(name, [])
