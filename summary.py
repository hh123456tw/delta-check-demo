"""報告摘要：LLM 寫句子，程式逐一核對。核對不過就不顯示 LLM 寫的。"""
import re

import rules
from sop import cited

CAUSE = ("可能", "疑似", "懷疑", "造成", "導致", "引起", "因為", "由於", "原因", "診斷")  # 摘要裡不准講原因；原因要另外附出處
NUMBER = r"\d+(?:\.\d+)?"


def facts(data):
    """給 LLM 看的事實；全部由程式算好，LLM 不用自己算。"""
    got = rules.check(data)
    now, prev = data["current"], data["previous"]
    return {"這次": now, "上次": prev, "相隔小時": data["hours"], "差": round(abs(now - prev), 1), "變化百分比": round(abs(now - prev) / prev * 100, 1),
            "方向": "上升" if now > prev else "下降" if now < prev else "不變", "危急下限": rules.LOW, "危急上限": rules.HIGH, "危急": got["critical"], "處置": got["action"]}


def problems(text, f):
    """摘要和原始資料對不上的地方；空清單就是全部對上。"""
    bad = []
    known = {v for v in f.values() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    bad += [f"資料裡沒有 {n}" for n in re.findall(NUMBER, text) if float(n) not in known]
    for name in ("這次", "上次"):
        said = re.findall(rf"{name}[^\d，。；]{{0,6}}({NUMBER})", text)
        if not said:
            bad.append(f"沒有寫{name}的數值")
        bad += [f"{name}寫成 {n}，應該是 {f[name]}" for n in said if float(n) != f[name]]
    bad += [f"方向寫成{w}，應該是{f['方向']}" for w in ("上升", "下降") if w in text and w != f["方向"]]
    if f["危急"] != ("危急" in text):
        bad.append("漏寫危急" if f["危急"] else "不是危急卻提到危急")
    if f["處置"] not in text:
        bad.append(f"沒有照規則寫「{f['處置']}」")
    return bad + [f"沒有出處就講原因（{w}）" for w in CAUSE if w in text.replace(f["處置"], "")]


def prompt(f, sop):
    return ("你幫醫檢師寫鉀離子結果摘要。只用下面的資料，寫一到兩句繁體中文。一定要寫「這次」和「上次」的數值，處置照抄。"
            "「危急」是「否」時不要提到危急。summary 裡不要講原因，不要自己算數字。"
            "處置不是「不提醒」時，從下面的 SOP 找最相關的一段，在 note 用一句話寫醫檢師下一步要確認什麼，並附出處；SOP 沒寫到就把 note、source、quote 留空。"
            '回 JSON：{"summary": "", "note": "", "source": "SOP-編號", "quote": "從那一段一字不改抄下來的依據"}\n' + "\n".join(f"{k}：{v if not isinstance(v, bool) else '是' if v else '否'}" for k, v in f.items())
            + "\n\n" + "\n\n".join(f"{c} {t}" for c, t in sop.items()))


def fixed(f):
    """LLM 兩次都不對時用的固定句子，數字直接從資料來。"""
    return f"這次 {f['這次']}，上次 {f['上次']}，{f['方向']}。{'屬於危急值。' if f['危急'] else ''}{f['處置']}。"


def write(data, sop, ask, tries=2):
    f = facts(data)
    text, wrong = prompt(f, sop), []
    for _ in range(tries):
        got = ask(text + (f"\n\n上一次寫錯：{'；'.join(wrong)}。請重寫。" if wrong else ""))
        said, note = str(got.get("summary") or ""), str(got.get("note") or "")
        wrong = problems(said, f)
        if not wrong:
            good = note and not cited(note, got.get("source"), got.get("quote"), sop)
            return {"summary": said, "by": "LLM", **({"note": note, "source": got["source"], "quote": got["quote"]} if good else {})}
    return {"summary": fixed(f), "by": "固定句子"}
