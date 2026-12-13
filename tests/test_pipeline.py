"""批次續抓：在哪一批斷線都不能漏、不能重複；更正要抓得到，舊的要留著。"""
import sqlite3

import pytest

from pipeline import SIZE, BadFormat, Broken, lis, run

# 每 10 筆共用同一個修改時間，讓同一秒的資料跨過批次邊界
SOURCE = [(i, f"2100-01-01 00:{i // 600:02}:{i // 10 % 60:02}", f"p{i % 7}", "2100-01-01 00:00:00", 4.0, "mEq/L") for i in range(1, SIZE * 3 + 8)]


def new():
    return sqlite3.connect(":memory:")


def stored(db, table="result"):
    return db.execute(f"SELECT * FROM {table} ORDER BY id, changed").fetchall()


@pytest.mark.parametrize("batch", [1, 2, 3, 4])
def test_resume_after_a_break_loses_and_repeats_nothing(batch):
    db = new()
    with pytest.raises(Broken):
        run(db, SOURCE, break_at=batch)
    run(db, SOURCE)
    assert stored(db) == SOURCE


def test_running_again_adds_nothing():
    db = new()
    run(db, SOURCE)
    run(db, SOURCE)
    assert stored(db) == SOURCE


def test_correction_becomes_current_and_the_old_value_stays():
    db = new()
    run(db, SOURCE)
    fixed = (3, "2100-02-01 00:00:00", *SOURCE[2][2:4], 7.5, "mEq/L")
    run(db, [r for r in SOURCE if r[0] != 3] + [fixed])  # LIS 只剩新的版本
    assert [r for r in stored(db) if r[0] == 3] == [SOURCE[2], fixed]
    assert [r for r in stored(db, "latest") if r[0] == 3] == [fixed]
    assert len(stored(db, "latest")) == len(SOURCE)


def test_late_row_with_the_same_second_as_the_checkpoint_is_not_lost():
    db = new()
    run(db, SOURCE[:-1])
    late = (99999, SOURCE[-2][1], *SOURCE[0][2:])
    run(db, SOURCE[:-1] + [late])
    assert late in stored(db)


def test_only_codes_leave_the_lis_side_and_the_database_has_no_key(tmp_path):
    import csv
    import gzip
    path, key = tmp_path / "lab.csv.gz", b"k" * 32
    with gzip.open(path, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["labevent_id", "subject_id", "itemid", "storetime", "charttime", "valuenum", "valueuom"])
        w.writerows([[1, "7654321", "50971", "2100-01-01 01:00:00", "2100-01-01 00:00:00", "4.0", "mEq/L"], [2, "7654321", "50971", "2100-01-02 01:00:00", "2100-01-02 00:00:00", "", "mEq/L"]])
    db = new()
    run(db, lis(key, path))
    dump = "\n".join(db.iterdump())
    assert "7654321" not in dump and key.decode() not in dump
    assert len({r[2] for r in stored(db)}) == 1
    assert [r[4] for r in stored(db)] == [4.0, None]


@pytest.mark.parametrize("at, value", [(4, "4.1"), (4, "空的"), (4, True), (5, "mg/dL"), (5, ""), (3, "2100/01/01"), (3, None), (1, "2100/01/01 08:00:00"), (1, "2100-1-1 8:00:00"), (1, "bad"), (4, float("nan")), (4, float("inf")), (2, ""), (1, None),
                                       (2, 7), (2, ["p1"]), (0, "1"), (0, 0), (0, 2**70), (4, 10**30)])
def test_a_changed_format_stops_everything_before_writing(at, value):
    db, bad = new(), list(SOURCE[-1])
    bad[at] = value
    with pytest.raises(BadFormat):
        run(db, [*SOURCE[:-1], tuple(bad)])
    assert db.execute("SELECT COUNT(*) FROM sqlite_master").fetchone() == (0,)  # 連表都還沒建


def test_one_missing_value_is_normal_and_is_kept():
    db, row = new(), (*SOURCE[0][:4], None, "mEq/L")
    run(db, [row])
    assert stored(db) == [row]


def test_a_correction_in_the_same_minute_is_kept_and_can_be_changed_back():
    db, old = new(), SOURCE[-1]
    for value in (4.0, 8.8, 8.8, 4.0, 4.0):  # LIS 每次只給目前的版本
        run(db, [(*old[:4], value, old[5])])
    assert [v for v, in db.execute("SELECT value FROM result ORDER BY rowid")] == [4.0, 8.8, 4.0]
    assert stored(db, "latest") == [old]


def test_an_old_version_never_replaces_a_newer_one():
    db, old = new(), SOURCE[0]
    newer = (old[0], SOURCE[-1][1], *old[2:4], 7.0, old[5])
    run(db, [newer])
    run(db, [old])
    assert stored(db) == [newer]
