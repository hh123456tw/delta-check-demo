"""SOP 問答：先找段落，LLM 只照段落回答並附原文，程式核對原文真的在裡面。"""
import re
from collections import Counter
from pathlib import Path

NUMBER = r"\d+(?:\.\d+)?"
NONE = "SOP 裡查不到，請問負責的醫檢師。"


def load(path="data/sop.md"):
    parts = re.findall(r"^## (SOP-\d+) (.+)\n(.+)$", Path(path).read_text(encoding="utf-8"), re.M)
    return {code: f"{title}\n{text}" for code, title, text in parts}


def pairs(text):
    text = re.sub(r"[^\w]", "", text.lower())
    return Counter(text[i:i + 2] for i in range(len(text) - 1))


def search(question, sop, top=3):
    """用相鄰兩個字重疊多少來排；越少段落出現的字越重要。"""
    has = {code: pairs(text) for code, text in sop.items()}
    seen = Counter(p for c in has.values() for p in c)
    score = {code: sum(1 / seen[p] for p in pairs(question) if p in c) for code, c in has.items()}
    return [c for c in sorted(score, key=score.get, reverse=True)[:top] if score[c] > 0]


def cited(text, source, quote, sop):
    """這句話的出處哪裡不對；空清單就是有憑有據。"""
    if source not in sop:
        return [f"沒有 {source or '出處'} 這一段"]
    bad = [] if isinstance(quote, str) and len(quote) >= 6 and quote in sop[source] else ["引用的原文不在那一段裡"]
    return bad + [f"那一段沒有 {n}" for n in re.findall(NUMBER, text.replace(source, "")) if n not in re.findall(NUMBER, sop[source])]


def answer(question, sop, ask):
    found = search(question, sop)
    if not found:
        return {"answer": NONE, "source": None}
    prompt = ("只用下面的 SOP 回答問題，用繁體中文一到兩句。SOP 沒有直接寫到就把 found 設成 false，不要用常識補。"
              '回 JSON：{"found": true 或 false, "answer": "", "source": "SOP-編號", "quote": "從那一段一字不改抄下來的依據"}\n\n'
              + "\n\n".join(f"{c} {sop[c]}" for c in found) + f"\n\n問題：{question}")
    for _ in range(2):  # 核對不過就重寫一次
        got = ask(prompt)
        if got.get("found") is False:
            break
        text = str(got.get("answer") or "")
        if text and got.get("source") in found and not cited(text, got["source"], got.get("quote"), sop):
            return {"answer": text, "source": got["source"], "quote": got["quote"]}
    return {"answer": NONE, "source": None}
