"""Delta Check 練習：同一位病人的鉀離子，這次和上次差多少。資料：MIMIC-IV Demo 2.2（已去識別化）。"""
import csv
import gzip
import sqlite3

from rules import HOURS, light

POTASSIUM = "50971"
SQL = """
WITH once AS (  -- 同一病人同一時間有兩筆時，只留編號最大的
  SELECT * FROM lab WHERE id IN (SELECT MAX(id) FROM lab GROUP BY patient, time)
), pairs AS (
  SELECT *, LAG(value) OVER w AS prev, LAG(id) OVER w AS prev_id,
         (julianday(time) - julianday(LAG(time) OVER w)) * 24 AS hours
  FROM once WINDOW w AS (PARTITION BY patient ORDER BY time)
)
SELECT * FROM pairs
"""


def load(path="data/labevents.csv.gz"):
    """回傳（有數值的資料, 沒有數值的筆數）。"""
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["itemid"] == POTASSIUM]
    good = [(int(r["labevent_id"]), r["subject_id"], r["charttime"], float(r["valuenum"]), r["comments"])
            for r in rows if r["valuenum"]]
    return good, len(rows) - len(good)


def pairs(good):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE lab (id INTEGER, patient TEXT, time TEXT, value REAL, comments TEXT)")
    db.executemany("INSERT INTO lab VALUES (?,?,?,?,?)", good)
    return [dict(r) for r in db.execute(SQL)]


if __name__ == "__main__":
    for prev, now, want in [(4.3, 4.3, "綠"), (3.6, 4.3, "黃"), (4.3, 5.8, "紅"), (3.7, 5.6, "紅"),
                            (5.3, 3.6, "紅"), (4.0, 5.2, "紅"), (4.0, 4.7, "綠")]:
        assert light(prev, now) == want, (prev, now)
    good, missing = load()
    every = pairs(good)
    ready = [r for r in every if r["prev"] is not None and r["hours"] <= HOURS]
    first = sum(r["prev"] is None for r in every)
    print(f"沒有數值 {missing}，同一時間重複 {len(good) - len(every)}，沒有上一次 {first}，"
          f"相隔超過 {HOURS} 小時 {len(every) - first - len(ready)}，可以比較 {len(ready)}")
    for color in "紅黃綠":
        n = sum(light(r["prev"], r["value"]) == color for r in ready)
        print(f"{color}燈 {n}，每 100 筆約 {n / len(ready) * 100:.1f}")
