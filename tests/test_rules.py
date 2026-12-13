import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from delta import pairs  # noqa: E402
from rules import BadInput, check, light  # noqa: E402

OK = {"unit": "mEq/L", "previous": 4.3, "current": 4.4, "hours": 24}


@pytest.mark.parametrize("prev, now, want", [
    (4.3, 4.3, "綠"), (3.6, 4.3, "黃"), (4.3, 5.8, "紅"), (5.3, 3.6, "紅"), (4.0, 5.2, "紅"), (4.0, 4.7, "綠")])
def test_light(prev, now, want):
    assert light(prev, now) == want


def test_only_compares_the_same_patient():
    rows = [(1, "王", "2026-01-01 08:00:00", 4.2, ""), (2, "陳", "2026-01-01 09:00:00", 5.7, ""),
            (3, "王", "2026-01-02 08:00:00", 4.3, "")]
    assert {r["id"]: r["prev"] for r in pairs(rows)} == {1: None, 2: None, 3: 4.2}


def test_high_but_steady_is_still_critical():
    got = check(OK | {"previous": 6.8, "current": 6.9})
    assert (got["delta"], got["critical"], got["action"]) == ("綠", True, "立即通知")


@pytest.mark.parametrize("value, want", [(2.4, True), (2.5, False), (6.5, False), (6.6, True)])
def test_critical_edges(value, want):
    assert check({"unit": "mEq/L", "current": value})["critical"] is want


@pytest.mark.parametrize("change", [
    {"current": None}, {"current": 0}, {"current": -1}, {"current": "5.8"}, {"current": True},
    {"current": float("nan")}, {"current": float("inf")}, {"current": 10**400}, {"previous": 0}, {"hours": None}, {"unit": "mg/dL"}, {"unit": None}])
def test_bad_input_is_an_error_not_a_guess(change):
    with pytest.raises(BadInput):
        check(OK | change)


def test_no_or_old_previous_is_not_compared():
    assert check({"unit": "mmol/L", "current": 4.2})["delta"] is None
    assert check(OK | {"hours": 73})["delta"] is None
    assert check(OK | {"hours": 72})["delta"] == "綠"


@pytest.mark.parametrize("value, odd", [(6.9, False), (20, False), (20.1, True), (25, True), (58, True)])
def test_impossibly_high_is_urgent_and_points_to_the_sample(value, odd):
    got = check({"unit": "mEq/L", "previous": 4.4, "current": value, "hours": 3})
    assert got["critical"] and got["suspect"] is odd
    assert ("抗凝血劑" in got["action"] and "抗凝血劑" in got["reason"]) is odd


def test_a_suspect_previous_result_is_not_used_for_comparison():
    got = check({"unit": "mEq/L", "previous": 25, "current": 4.4, "hours": 3})
    assert (got["delta"], got["critical"], got["suspect"]) == (None, False, False)
    assert "25" not in got["reason"] and "確認" in got["reason"]


@pytest.mark.parametrize("bad", [{"hours": None}, {"hours": -1}, {"previous": 0}, {"previous": "4.2"}])
def test_a_broken_previous_result_never_hides_a_critical_one(bad):
    got = check(OK | {"current": 25} | bad)
    assert got["critical"] and got["suspect"] and got["delta"] is None and "上一次的資料有問題" in got["reason"]
    with pytest.raises(BadInput):
        check(OK | bad)
