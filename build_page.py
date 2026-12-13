"""產生 index.html（審核工作台）與 data/rules.json（門檻的數字，給 build_how.py 用）。從專案根目錄執行。

數字全部現算。"""
import csv
import gzip
import hashlib
import json
import random
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import pandas as pd

import rules
import swap
from delta import POTASSIUM, load, pairs
from sop import cited
from sop import load as load_sop
from summary import facts, problems

# ---------- 數字 ----------
good, missing = load()
every = pairs(good)
first = sum(r["prev"] is None for r in every)
ready = swap.comparable()
late = len(every) - first - len(ready)
total, dup, n = len(good) + missing, len(good) - len(every), len(ready)
lights = Counter(rules.light(r["prev"], r["value"]) for r in ready)
danger = [r for r in ready if rules.critical(r["value"])]
quiet = sum(rules.light(r["prev"], r["value"]) == "綠" for r in danger)  # 危急，但 Delta 是綠燈


def recount():
    """不用 SQL，改用 pandas 重算燈號筆數，拿來核對。"""
    d = pd.read_csv("data/labevents.csv.gz", dtype={"itemid": str}, low_memory=False)
    d = d[(d.itemid == POTASSIUM) & d.valuenum.notna()].sort_values("labevent_id")
    d = d.drop_duplicates(["subject_id", "charttime"], keep="last")
    d["time"] = pd.to_datetime(d.charttime)
    d = d.sort_values(["subject_id", "time"])
    by = d.groupby("subject_id")
    d["prev"], d["hours"] = by.valuenum.shift(), by.time.diff().dt.total_seconds() / 3600
    d = d[d.prev.notna() & (d.hours <= rules.HOURS)]
    diff = (d.valuenum - d.prev).abs().round(2)
    red = diff >= rules.RED
    yellow = ~red & (diff / d.prev * 100 > rules.YELLOW)
    return {"紅": int(red.sum()), "黃": int(yellow.sum()), "綠": int((~red & ~yellow).sum())}


assert recount() == dict(lights), (recount(), lights)

trials = [swap.swapped(ready, s) for s in range(300)]
NEVER = 1e9


def option(red, yellow):
    """某組門檻下，平常亮燈 %、貼錯標籤亮燈的平均與 95% 區間。"""
    keep = rules.RED, rules.YELLOW
    rules.RED, rules.YELLOW = red, yellow
    try:
        lit = sum(rules.light(r["prev"], r["value"]) != "綠" for r in ready) / n * 100
        hits = sorted(sum(rules.light(a, b) != "綠" for a, b in t) for t in trials)
    finally:
        rules.RED, rules.YELLOW = keep
    return lit, sum(hits) / len(hits), hits[7], hits[292]


R, Y = rules.RED, rules.YELLOW
opts = [(f"只用差值 ≥ {R}", *option(R, NEVER))] + [(f"變化 > {y}%", *option(R, y)) for y in (Y, 13.33, 10, 5)]
assert option(NEVER, Y) == option(R, Y)  # 紅燈沒有多抓，只分輕重
red, chosen, loose = opts[0], opts[1], opts[-1]
lift = lambda o: f"{o[2] / o[1]:.1f}"

# ---------- 工作台的清單 ----------
NOTES = [("hemolysis falsely elevates", "溶血會讓這個數值偏高"), ("verified by alternate", "已用另一種方法確認"), ("verified by replicate", "已重測確認"),
         ("not hemolyzed", "檢體沒有溶血"), ("new reference range", "參考範圍已更新"), ("___", "原始備註在去識別化時已遮蔽")]


def note(raw):
    """備註的中文意思加原文；沒有備註回 None。"""
    if not raw:
        return None
    text = raw.lower()
    if raw == "___":
        return NOTES[-1][1]
    return "；".join(zh for key, zh in NOTES[:-1] if key in text) + f"（原文：{raw}）"


when = datetime.fromisoformat
past = defaultdict(list)
for r in sorted(every, key=lambda r: r["time"]):
    past[r["patient"]].append(r)


def case(patient, time, value, comment):
    """一筆待審結果。只留相隔時數，不留病人編號與日期。"""
    before = [(round((when(time) - when(r["time"])).total_seconds() / 3600, 2), r["value"]) for r in past[patient] if r["time"] < time][-6:]
    hours, prev = before[-1] if before else (None, None)
    return {"body": {"unit": "mEq/L", "previous": prev, "current": value, "hours": hours}, "history": before, "note": note(comment)}


def queue(seed=1):
    """固定規則：全部危急值、1 筆原始資料就缺值的，其餘每類用固定種子抽。一位病人只出現一次，紅燈與黃燈各至少 1 筆有溶血備註。"""
    rng, used, picked = random.Random(seed), set(), []

    def take(rows, count):
        rows = [r for r in rows if r["patient"] not in used]
        rng.shuffle(rows)
        for r in rows:
            if count and r["patient"] not in used:
                used.add(r["patient"])
                picked.append(case(r["patient"], r["time"], r["value"], r["comments"]))
                count -= 1
        assert count == 0

    calm = [r for r in ready if not rules.critical(r["value"])]
    take(danger, len({r["patient"] for r in danger}))
    with gzip.open("data/labevents.csv.gz", "rt", encoding="utf-8", newline="") as f:
        take([{"patient": r["subject_id"], "time": r["charttime"], "value": None, "comments": r["comments"]}
              for r in csv.DictReader(f) if r["itemid"] == POTASSIUM and not r["valuenum"]], 1)
    for color, count in (("紅", 4), ("黃", 5), ("綠", 5)):
        rows = [r for r in calm if rules.light(r["prev"], r["value"]) == color]
        marked = [r for r in rows if "hemolysis" in r["comments"].lower()] if color != "綠" else []
        take(marked, bool(marked))
        take(rows, count - bool(marked))
    take([r for r in every if r["prev"] is not None and r["hours"] > rules.HOURS and not rules.critical(r["value"])], 1)
    take([r for r in every if r["prev"] is None and not rules.critical(r["value"])], 1)
    for text, unit, value in (("單位是 mg/dL", "mg/dL", 16.4), (f"鉀超過 {rules.ODD}，懷疑混到 EDTA 抗凝血劑", "mEq/L", 25)):
        picked.append({"test": True, "body": {"unit": unit, "previous": 4.2, "current": value, "hours": 24}, "history": [(24, 4.2)], "note": "測試案例：" + text})
    rng.shuffle(picked)
    return [{"id": f"K-{i:02}", **c} for i, c in enumerate(picked, 1)]


cases = queue()
sop = load_sop()
for s in json.loads(Path("data/summaries.json").read_text(encoding="utf-8")):  # 上架前再核對一次
    assert not problems(s["summary"], facts(s["body"])) and ("note" not in s or not cited(s["note"], s["source"], s["quote"], sop)), s
    for c in cases:
        if c["body"] == s["body"]:
            c["ai"] = {k: s[k] for k in ("summary", "note", "source", "quote") if k in s}
real = sum(not c.get("test") for c in cases)
LO, HI = 2, 9  # 橫條與趨勢圖共用的刻度
assert all(LO <= v <= HI for c in cases for _, v in c["history"])
bundle = {"cases": cases, "lo": LO, "hi": HI, "low": rules.LOW, "high": rules.HIGH, "red": R, "yellow": Y}
bundle["version"] = hashlib.sha256(json.dumps(bundle).encode()).hexdigest()[:8]
product = Path("product.template.html").read_text(encoding="utf-8")
assert product.count("__DATA__") == 1
Path("index.html").write_text(product.replace("__DATA__", json.dumps(bundle, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")), encoding="utf-8")

Path("data/rules.json").write_text(json.dumps({"options": [{"name": o[0], "usual": o[1], "swapped": o[2], "used": o is chosen} for o in opts], "lights": dict(lights), "danger": len(danger), "quiet": quiet,
                                               "total": total, "missing": missing, "dup": dup, "first": first, "late": late, "ready": n}, ensure_ascii=False), encoding="utf-8")
print(len(cases), "筆待審；", dict(lights), "危急", len(danger), "其中變化正常", quiet)
