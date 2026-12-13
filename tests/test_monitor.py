"""整體監控：壞資料要告警，正常的日子不能亂叫。"""
import pytest

from monitor import alerts

DAY = [(i, "t", "p", "t", 7.0 if i == 0 else 4.1, "mEq/L") for i in range(300)]
change = lambda f: [(*r[:4], f(r[4]), r[5]) for r in DAY]


def test_a_normal_day_is_quiet_even_with_a_few_missing_and_critical():
    assert alerts(DAY, 300) == []
    assert alerts([*DAY, *[(*DAY[0][:4], None, "mEq/L")] * 3], 300) == []


@pytest.mark.parametrize("rows, word", [
    (change(lambda v: None), "沒有數值"), (change(lambda v: v / 10), "危急值占 100%"), (DAY[:30], "收到 30 筆"), ([], "收到 0 筆"), (DAY * 3, "收到 900 筆")])
def test_each_bad_day_says_what_is_wrong(rows, word):
    got = alerts(rows, 300)
    assert len(got) == 1 and word in got[0]
