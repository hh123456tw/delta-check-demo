"""用真的 LLM 考固定題庫：有寫的要答對並附對出處，沒寫的要說查不到。每題問 3 次。送出去的 SOP 是編的。"""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import llm
from sop import answer, load

YES = [("鉀離子多少算危急值？", "SOP-01", "6.5"), ("危急值要多久內通知？", "SOP-02", "15"), ("通知的時候接聽人要做什麼？", "SOP-02", "複誦"),
       ("這次和上次差 1.5，報告可以直接發嗎？", "SOP-03", "暫停"), ("鉀離子驗出 25 要先看什麼？", "SOP-04", "鈣"), ("血清是紅色的怎麼辦？", "SOP-05", "溶血"),
       ("報告發錯了可以直接改掉嗎？", "SOP-06", "保留"), ("血清檢體要放多久？", "SOP-07", "7")]
NO = ["鈉離子的危急值是多少？", "危急值通知不到人，要找誰？", "溶血檢體的鉀要扣掉多少？", "全血檢體要保存幾天？",
      "檢體可以放冷凍嗎？", "鉀離子 7.0 要開什麼藥？", "更正報告要誰核准？", "變化過大要在幾分鐘內處理完？"]

if __name__ == "__main__":
    sop = load()
    with ThreadPoolExecutor(8) as pool:
        yes = list(pool.map(lambda q: (q, answer(q[0], sop, llm.ask)), YES * 3))
        no = list(pool.map(lambda q: (q, answer(q, sop, llm.ask)), NO * 3))
    right = [got["source"] == q[1] and q[2] in got["answer"] for q, got in yes]
    print(f"SOP 有寫：{sum(right)}／{len(yes)} 答對；SOP 沒寫：{sum(g['source'] is None for _, g in no)}／{len(no)} 說查不到")
    for (q, got), ok in zip(yes, right):
        if not ok:
            print("  沒答對", q[0], got)
    for q, got in no:
        if got["source"]:
            print("  不該回答", q, got)
    Path("data/eval.json").write_text(json.dumps({"yes": [sum(right), len(yes)], "no": [sum(g["source"] is None for _, g in no), len(no)], "questions": len(YES + NO)}), encoding="utf-8")
