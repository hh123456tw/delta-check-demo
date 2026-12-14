"""總結頁要用的數字，全部重新量一次，存成 data/measured.json。約 2 分鐘。"""
import json
import sqlite3
import statistics
import time
from pathlib import Path

import pipeline
from daily import daily
from experiments import hb_more_patients as more
from experiments import nightly_demo as sql
from experiments.hb_risk import MODELS, score
from monitor import alerts, report
from pipeline import SIZE, Broken, lis, run
from tools.mutate import report as broken

out = {}
source = lis(b"k" * 32)
db = sqlite3.connect(":memory:")
try:
    run(db, source, break_at=4)
except Broken:
    pass
run(db, source)
saved, unique = db.execute("SELECT COUNT(*), COUNT(DISTINCT id) FROM result").fetchone()
out["pipeline"] = {"source": len(source), "lost": len(source) - unique, "twice": saved - unique, "patients": db.execute("SELECT COUNT(DISTINCT patient) FROM result").fetchone()[0], "size": SIZE}

keep = pipeline.BACK, pipeline.fresh  # 只靠 checkpoint、拿掉去重再跑一次
pipeline.BACK, pipeline.fresh = 0, lambda db, rows, start: rows
raw = sqlite3.connect(":memory:")
try:
    run(raw, source, break_at=4)
except Broken:
    pass
run(raw, source)
pipeline.BACK, pipeline.fresh = keep
out["pipeline"]["twice_without"] = raw.execute("SELECT COUNT(*) - COUNT(DISTINCT id) FROM result").fetchone()[0]


def ms(text):
    used = []
    for _ in range(3):
        start = time.perf_counter()
        rows = sql.db.execute(text).fetchall()
        used.append((time.perf_counter() - start) * 1000)
    return rows, statistics.median(used)


right, a = ms(sql.ALL)
cut, b = ms(sql.CUT)
same, c = ms(sql.ONLY)
assert same == right
sql.db.execute("CREATE INDEX lab_patient_day ON lab (patient, day)")
sql.db.execute("CREATE INDEX lab_day ON lab (day)")
same, d = ms(sql.ONLY)
assert same == right
out["sql"] = {"all": a, "cut": b, "cut_found": sum(r[2] is not None for r in cut), "only": c, "index": d, "tonight": len(right)}

tree, simple = MODELS["梯度提升樹"], MODELS["只看血紅素"]
auc = lambda m, by: float(score(more.x, *m, by)[:, 0].mean())
out["model"] = {"random": auc(tree, False), "patient": auc(tree, True), "simple": auc(simple, True), "rows": len(more.x), "events": int(more.x.y.sum()), "people": int(more.x[more.x.y == 1].subject_id.nunique()),
                "curve": {name: [sum(more.got[name, n]) / len(more.got[name, n]) for n in (20, 40, 60, 80)] for name in ("只看血紅素", "梯度提升樹")}}

change = lambda f: [(*r[:4], f(r[4]), r[5]) for r in source]
days = {"平常": source, "小數點跑掉": change(lambda v: v and v / 10), "只送來一成": source[::10], "數值全空": change(lambda v: None)}
out["monitor"] = {k: {**report(v), "why": alerts(v, len(source))} for k, v in days.items()}
for k, v in days.items():
    assert daily(sqlite3.connect(":memory:"), v, len(source))[0] == ("正常" if k == "平常" else "暫停使用")
ordered = sorted(source, key=lambda r: r[1])
batches = [ordered[i:i + 300] for i in range(0, len(ordered) - 299, 300)]
out["false_alarms"] = [sum(bool(alerts(x, len(x))) for x in batches), len(batches)]
out["tests"], out["broken"] = broken()
Path("data/measured.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False))
