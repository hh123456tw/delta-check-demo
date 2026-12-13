"""替工作台要處理的案例先寫好 AI 摘要，存成 data/summaries.json。只送數值與時數，不送病人編號與日期。"""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import llm
import rules
from sop import load
from summary import write

page = Path("index.html").read_text(encoding="utf-8")
cases = json.loads(re.search(r"const DATA=(.*);\n", page)[1])["cases"]
todo = []
for c in cases:
    b = c["body"]
    if b["unit"] in rules.UNITS and b["current"] and b["previous"] and rules.check(b)["action"] != "不提醒":
        todo.append(b)
with ThreadPoolExecutor(8) as pool:
    done = list(pool.map(lambda b: write(b, load(), llm.ask), todo))
Path("data/summaries.json").write_text(json.dumps([{"body": b, **d} for b, d in zip(todo, done)], ensure_ascii=False, indent=1), encoding="utf-8")
print(len(todo), "筆，LLM 寫的", sum(d["by"] == "LLM" for d in done), "，附出處", sum("note" in d for d in done))
