"""每天的批次：異常那批整個擋住，舊資料不動；修好重跑要一筆不漏。"""
import sqlite3

import pytest

from daily import daily

day = lambda d, value=4.1, n=100: [(d * 1000 + i, f"2100-01-{d:02} 08:00:00", f"p{i}", f"2100-01-{d:02} 07:00:00", value, "mEq/L") for i in range(n)]
count = lambda db: db.execute("SELECT COUNT(*) FROM result").fetchone()[0]


def start():
    db = sqlite3.connect(":memory:")
    assert daily(db, day(1), 100) == ("正常", [])
    return db


def test_a_bad_day_is_held_then_the_fixed_data_comes_in_complete():
    db = start()
    status, reasons = daily(db, day(1) + day(2, 0.41), 100)
    assert status == "暫停使用" and "危急值" in reasons[0] and count(db) == 100
    assert daily(db, day(2), 100)[0] == "正常" and count(db) == 200
    assert [s for s, in db.execute("SELECT status FROM daily_log")] == ["正常", "暫停使用", "正常"]


def test_a_person_can_release_a_batch_that_was_right():
    db = start()
    assert daily(db, day(2, n=30), 100)[0] == "暫停使用"
    assert daily(db, day(2, n=30), 100, accept=True)[0] == "人工放行" and count(db) == 130


def test_a_broken_format_cannot_be_released():
    db = start()
    assert daily(db, day(2, "4.1"), 100, accept=True)[0] == "暫停使用" and count(db) == 100


def test_a_day_of_nan_is_held_like_a_day_of_blanks():
    db = start()
    assert daily(db, day(2, float("nan")), 100, accept=True)[0] == "暫停使用" and count(db) == 100


def test_rows_already_stored_do_not_count_as_today():
    db = start()
    assert daily(db, day(1) + day(2, n=10), 10) == ("正常", []) and count(db) == 110


def test_a_bad_change_time_is_held_and_later_days_still_come_in():
    db, bad = start(), day(2)
    bad[0] = (bad[0][0], "2100/01/02 08:00:00", *bad[0][2:])
    assert daily(db, bad, 100)[0] == "暫停使用" and count(db) == 100
    assert daily(db, day(2), 100)[0] == "正常" and daily(db, day(3), 100)[0] == "正常" and count(db) == 300


def test_a_held_day_still_comes_in_after_later_days():
    db = start()
    assert daily(db, day(2, 0.41), 100)[0] == "暫停使用"
    assert daily(db, day(3), 100)[0] == "正常"
    assert daily(db, day(2), 100)[0] == "正常" and count(db) == 300


def test_rows_that_arrive_late_are_not_lost():
    db = start()
    assert daily(db, day(1) + day(2, n=10), 100)[0] == "暫停使用"
    assert daily(db, day(1) + day(2, n=10) + day(3), 100)[0] == "正常"
    daily(db, day(1) + day(2) + day(3), 100)
    assert count(db) == 300


def test_a_break_in_the_middle_leaves_nothing_and_the_rerun_is_complete():
    db = start()
    db.execute("CREATE TRIGGER cut BEFORE INSERT ON result WHEN NEW.id = 2050 BEGIN SELECT RAISE(ABORT, '斷線'); END")
    with pytest.raises(sqlite3.Error):
        daily(db, day(2), 100)
    assert count(db) == 100 and db.execute("SELECT COUNT(*) FROM daily_log").fetchone() == (1,)
    db.execute("DROP TRIGGER cut")
    assert daily(db, day(2), 100)[0] == "正常" and count(db) == 200
