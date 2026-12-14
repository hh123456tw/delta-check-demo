"""請 AI 替工作台裡危急值與變化過大的案例挑 SOP，存成 data/picks.json。只送數值與時數，不送病人編號與日期。"""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import llm
import rules
from sop import load, pick

if __name__ == "__main__":
    page = Path("index.html").read_text(encoding="utf-8")
    cases = [c["body"] for c in json.loads(re.search(r"const DATA=(.*);\n", page)[1])["cases"]]
    todo = [b for b in cases if b["unit"] in rules.UNITS and b["current"]]
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda b: pick(b, load(), llm.ask), todo))
    done = [{"body": b, "source": s} for b, s in zip(todo, got) if s]
    Path("data/picks.json").write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(done), "筆挑到 SOP")
