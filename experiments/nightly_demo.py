"""每晚只有約 3,000 筆新結果，卻要和歷史的 300 萬筆比。比較四種寫法的時間，並核對結果。資料是編的。"""
import random
import sqlite3
import statistics
import time

rng = random.Random(1)
TONIGHT = 1000
db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE lab (id INTEGER PRIMARY KEY, patient INTEGER, day INTEGER, value REAL)")
db.executemany("INSERT INTO lab (patient, day, value) VALUES (?,?,?)",
               ((rng.randrange(200_000), rng.randrange(TONIGHT), round(rng.uniform(3, 6), 1)) for _ in range(3_000_000)))
db.executemany("INSERT INTO lab (patient, day, value) VALUES (?,?,?)",
               ((p, TONIGHT, round(rng.uniform(3, 6), 1)) for p in rng.sample(range(200_000), 3000)))

PAIR = "SELECT id, day, value, LAG(value) OVER (PARTITION BY patient ORDER BY day, id) AS prev FROM lab"
ALL = f"SELECT id, value, prev FROM ({PAIR}) WHERE day = {TONIGHT} ORDER BY id"
CUT = f"SELECT id, value, prev FROM ({PAIR} WHERE day = {TONIGHT}) ORDER BY id"
ONLY = f"SELECT id, value, prev FROM ({PAIR} WHERE patient IN (SELECT patient FROM lab WHERE day = {TONIGHT})) WHERE day = {TONIGHT} ORDER BY id"


def show(name, sql, times=3):
    used = []
    for _ in range(times):
        start = time.perf_counter()
        rows = db.execute(sql).fetchall()
        used.append((time.perf_counter() - start) * 1000)
    plan = " / ".join(r[3] for r in db.execute("EXPLAIN QUERY PLAN " + sql))
    print(f"{name}：{statistics.median(used):,.0f} 毫秒，{len(rows)} 筆，找到上一次的 {sum(r[2] is not None for r in rows)} 筆\n    {plan}")
    return rows


if __name__ == "__main__":
    right = show("A 全部比完，再挑今晚的", ALL)
    cut = show("B 先挑今晚的，再比", CUT)
    db.execute("CREATE INDEX lab_patient_day ON lab (patient, day)")
    db.execute("CREATE INDEX lab_day ON lab (day)")
    assert show("C 寫法同 A，加索引", ALL) == right
    assert show("D 只比今晚有驗的病人，加索引", ONLY) == right
    assert cut != right
