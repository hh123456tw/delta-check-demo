"""用真的 LLM 考固定題庫：有寫的要答對並附對出處，沒寫的要說查不到。每題問 3 次。送出去的數值和 SOP 都是編的。"""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import llm
from sop import answer, load
from summary import facts, problems, write

YES = [("鉀離子多少算危急值？", "SOP-01", "6.5"), ("危急值要多久內通知？", "SOP-02", "15"), ("通知的時候接聽人要做什麼？", "SOP-02", "複誦"),
       ("這次和上次差 1.5，報告可以直接發嗎？", "SOP-03", "暫停"), ("鉀離子驗出 25 要先看什麼？", "SOP-04", "鈣"), ("血清是紅色的怎麼辦？", "SOP-05", "溶血"),
       ("報告發錯了可以直接改掉嗎？", "SOP-06", "保留"), ("血清檢體要放多久？", "SOP-07", "7")]
NO = ["鈉離子的危急值是多少？", "危急值通知不到人，要找誰？", "溶血檢體的鉀要扣掉多少？", "全血檢體要保存幾天？",
      "檢體可以放冷凍嗎？", "鉀離子 7.0 要開什麼藥？", "更正報告要誰核准？", "變化過大要在幾分鐘內處理完？"]
CASES = [(6.3, 6.9, 9.1), (4.2, 4.3, 24), (4.1, 2.3, 6), (4.3, 5.8, 12), (3.6, 4.3, 20), (4.2, 25, 24)]

if __name__ == "__main__":
    sop = load()
    with ThreadPoolExecutor(8) as pool:
        yes = list(pool.map(lambda q: (q, answer(q[0], sop, llm.ask)), YES * 3))
        no = list(pool.map(lambda q: (q, answer(q, sop, llm.ask)), NO * 3))
        one = lambda c: (c, write({"unit": "mEq/L", "previous": c[0], "current": c[1], "hours": c[2]}, sop, llm.ask))
        notes = list(pool.map(one, CASES * 3))
    right = [got["source"] == q[1] and q[2] in got["answer"] for q, got in yes]
    print(f"SOP 有寫：{sum(right)}／{len(yes)} 答對；SOP 沒寫：{sum(g['source'] is None for _, g in no)}／{len(no)} 說查不到")
    for (q, got), ok in zip(yes, right):
        if not ok:
            print("  沒答對", q[0], got)
    for q, got in no:
        if got["source"]:
            print("  不該回答", q, got)
    Path("data/eval.json").write_text(json.dumps({"yes": [sum(right), len(yes)], "no": [sum(g["source"] is None for _, g in no), len(no)], "summary": [sum(g["by"] == "LLM" for _, g in notes), len(notes)], "questions": len(YES + NO)}), encoding="utf-8")
    print(f"摘要：LLM 寫的 {sum(g['by'] == 'LLM' for _, g in notes)}／{len(notes)}，有附出處的補充 {sum('note' in g for _, g in notes)}")
    for (prev, now, _), got in notes[:len(CASES)]:
        print(f"  {prev}→{now}", got)
