"""產生 how.html：證據、決定與程式放在同一頁。數字讀 data/measured.json、data/eval.json、data/rules.json。"""
import json
from html import escape
from pathlib import Path

M, E, G = (json.loads(Path("data", f).read_text(encoding="utf-8")) for f in ("measured.json", "eval.json", "rules.json"))
PICKS = json.loads(Path("data/picks.json").read_text(encoding="utf-8"))
P, Q, H, D = M["pipeline"], M["sql"], M["model"], M["monitor"]
assert P["lost"] == P["twice"] == Q["cut_found"] == M["false_alarms"][0] == 0


def flow(*steps):
    """一串方塊；前面加 ! 是擋下來，加 * 是重點。"""
    out = [f'<li class="{"stop" if s[0] == "!" else "key" if s[0] == "*" else ""}">{"<br>".join(map(escape, s.lstrip("!*").split("|")))}</li>' for s in steps]
    return f'<ol class="flow">{"".join(out)}</ol>'


def bars(rows, top, unit=""):
    """rows：（名稱, 數值, 顯示文字, 樣式）。"""
    return '<div class="bars">' + "".join(
        f'<div class="row {c}"><span>{escape(n)}</span><i><b style="width:{max(v / top * 100, .6):.1f}%"></b></i><strong>{t}{unit}</strong></div>' for n, v, t, c in rows) + "</div>"


def curve():
    W, HH, L, R, T, B, lo, hi = 560, 230, 46, 176, 16, 34, .70, .77
    X = lambda i: L + i * (W - L - R) / 3
    Y = lambda v: T + (hi - v) / (hi - lo) * (HH - T - B)
    s = [f'<svg viewBox="0 0 {W} {HH}" role="img" aria-label="病人數越多，複雜模型分數越高，80 位時追平只看血紅素">']
    s += [f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/><text x="{L - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">{v:.2f}</text>' for v in (.70, .72, .74, .76)]
    s += [f'<text x="{X(i):.1f}" y="{HH - 12}" text-anchor="middle">{n} 位</text>' for i, n in enumerate((20, 40, 60, 80))]
    for name, c, dy in (("只看血紅素", "base", -5), ("梯度提升樹", "main", 15)):
        v = H["curve"][name]
        s.append(f'<polyline class="{c}" points="{" ".join(f"{X(i):.1f},{Y(y):.1f}" for i, y in enumerate(v))}"/>' + "".join(f'<circle class="{c}" cx="{X(i):.1f}" cy="{Y(y):.1f}" r="4"><title>{y:.3f}</title></circle>' for i, y in enumerate(v)))
        s.append(f'<text class="name" x="{X(3) + 10:.1f}" y="{Y(v[3]) + dy:.1f}">{"簡單方法" if c == "base" else "複雜模型"} {v[3]:.3f}</text>')
    return "".join(s) + "</svg>"


def days():
    pct = lambda v: "算不出來" if v is None else f"{v:.0%}" if v in (0, 1) else f"{v:.1%}"
    body = ""
    for name, d in D.items():
        why, count, gone, hot = "".join(d["why"]), d["筆數"], d["缺值比例"], d["危急比例"]
        cell = lambda text, bad: f'<td class="{"bad" if bad else ""}">{text}</td>'
        body += (f'<tr><th scope="row">{name}</th>{cell(format(count, ","), "收到" in why)}{cell(pct(gone), "沒有數值" in why)}{cell(pct(hot), "危急值占" in why)}'
                 f'<td class="{"hold" if why else "ok"}">{"整批擋住，記下原因" if why else "正常使用"}</td></tr>')
    return f'<table class="days"><thead><tr><th></th><th scope="col">筆數</th><th scope="col">沒有數值</th><th scope="col">危急值</th><th scope="col">系統怎麼做</th></tr></thead><tbody>{body}</tbody></table>'


ms = lambda v: f"{v:,.0f}"
USED = next(o for o in G["options"] if o["used"])
LOOSE = G["options"][-1]
DIFF = G["options"][0]  # 只用差值


def trade():
    rows = "".join(f'<div class="pair{" used" if o["used"] else ""}"><span>{escape(o["name"])}{"<em>採用</em>" if o["used"] else ""}</span><i><b class="u" style="width:{o["usual"]:.1f}%"></b><small>{o["usual"]:.0f}</small></i>'
                   f'<i><b class="h" style="width:{o["swapped"]:.1f}%"></b><small>{o["swapped"]:.0f}</small></i><strong>{o["swapped"] / o["usual"]:.1f} 倍</strong></div>' for o in G["options"])
    return f'<div class="trade"><p class="key"><span class="u">平常每 100 筆提醒幾筆</span><span class="h">標籤貼錯時提醒幾筆（模擬）</span></p>{rows}</div>'


def code(*files):
    return "".join(f'<details><summary><code>{f}</code>{what}</summary><pre tabindex="0">{escape(Path(f).read_text(encoding="utf-8").strip())}</pre></details>' for f, what in files)


# 步驟：（名稱, 我的決定, 沒選的做法, 圖, 證據, 限制, 程式）
STEPS = [
    ("資料進來", "斷線就從上次抓到的地方接著抓，重複的去掉就好，不用整批重來。姓名和身分證不要進系統。報告更正後，舊的那份也要留。",
     "直接用新結果蓋掉舊的。這樣以後查不到報告改過什麼。",
     flow("LIS|姓名、身分證不送出", "*病歷號換成代碼", f"每批 {P['size']} 筆", "檢查格式|去掉重複", "資料庫|新舊版本都留"),
     [(f"{P['source']:,}", "筆，抓到一半斷線再接著抓"), ("0", f"筆重複，沒處理的話會多 {P['twice_without']} 筆"), ("0", "筆漏掉")],
     "這裡的 LIS 是模擬的。病歷號換成代碼後，有金鑰的人還是查得到是誰。示範資料的日期被移到未來，所以沒有檢查「修改時間比今天還晚」的資料。每次會往回多看 30 天，更久以前才補來的資料要另外處理。",
     [("pipeline.py", "分批、續抓、去重、留版本"), ("deidentify.py", "換代碼"), ("tests/test_pipeline.py", "四個地方各斷線一次")]),
    ("異常提示", "鉀驗出 25 還是要處理，先確認抗凝血劑。複檢回來是 4.3，原本的 25 也不刪，標成疑似錯誤。",
     f"把門檻降到 5%。標籤貼錯可以抓到 {LOOSE['swapped']:.0f}%，可是平常每 100 筆也會跳 {LOOSE['usual']:.0f} 次提醒，看久了就不會理它。",
     flow("鉀 25", "*立即處理|先確認抗凝血劑", "留住複檢|不能直接放行", "複檢 4.3|另存一筆", "和 4.2 比|不和 25 比") + trade()
     + f'<h3>為什麼用兩個門檻</h3><p class="note">只看有沒有差到 1.2，平常每 100 筆提醒 {DIFF["usual"]:.0f} 筆，標籤貼錯抓到 {DIFF["swapped"]:.0f}%。加上變化超過 17.55%，抓到 {USED["swapped"]:.0f}%，平常的提醒也增加到 {USED["usual"]:.0f} 筆。所以差到 1.2 是紅燈，先暫停發報告。只超過 17.55% 是黃燈，發報告前多看一眼。</p>',
     [(f"{USED['swapped'] / USED['usual']:.1f} 倍", "標籤貼錯時跳提醒的機會，和平常比"), (f"{G['quiet']}／{G['danger']}", "筆危急值和上次差不多，只看變化會漏掉")],
     f"貼錯的標籤還是會漏掉大約 {100 - USED['swapped']:.0f}%，條碼核對不能省。檢體溶血也會讓鉀假性偏高，現在的資料沒有溶血指數，程式看不出來，要請醫檢師看檢體。門檻和危急值是查文獻來的，「超過 20」是示範用的設定，上線前要請醫檢師決定。",
     [("rules.py", "規則，畫面與分析共用同一份"), ("api/check.py", "檢查 API"), ("tests/test_rules.py", "邊界值與壞資料")]),
    ("SQL 效能", "每晚只有一部分病人有新結果，直接用代碼找到同一個人，比他自己以前的就好。",
     f"只拿今晚的結果來比。{ms(Q['cut'])} 毫秒就跑完，可是 {Q['tonight']:,} 筆都找不到上一次，程式也不會報錯。",
     bars([("300 萬筆全部比", Q["all"], ms(Q["all"]), "dim"), ("只比今晚的病人", Q["only"], ms(Q["only"]), "dim"), ("再加索引", Q["index"], ms(Q["index"]), "")], Q["all"], " 毫秒"),
     [(f"{Q['all'] / Q['index']:.0f} 倍", "全部比和加索引後的差距"), (f"{Q['tonight']:,}", "筆，和全部比完的結果一樣")],
     "300 萬筆是產生出來的資料，用 SQLite 測的。換到 SQL Server 或 Oracle，時間函數要改，速度也要重測。",
     [("experiments/nightly_demo.py", "四種寫法與執行計畫"), ("delta.py", "配對同一位病人的上一次")]),
    ("風險預測", "預測 72 小時內血紅素會不會掉 2 以上。這件事夠危急，發生的次數也夠多。",
     "預測鉀會不會變成危急值。能和上一次比較的只有 5 位病人發生過，太少了。",
     '<h3>分辨得準不準（AUC）</h3><p class="note">找一筆後來有掉的、一筆沒掉的，看模型有沒有把有掉的那筆排在前面。0.5 是亂猜，1 是全對。</p>'
     + bars([("複雜模型：考看過的病人", H["random"], f"{H['random']:.2f}", "dim"), ("複雜模型：考沒看過的病人", H["patient"], f"{H['patient']:.2f}", ""), ("簡單方法：只看血紅素", H["simple"], f"{H['simple']:.2f}", "")], 1)
     + '<p class="note">換成沒看過的病人，複雜模型沒有贏過只看血紅素，所以先不用。</p><h3>病人多一點會不會比較準</h3><p class="note">會。到 80 位病人時，兩個已經差不多，以後院內資料多一點可以再試。這張圖另外跑了 60 輪，數字和上面差一點點。</p>' + curve(),
     [(f"{H['events']}", f"次血紅素掉 2 以上，來自 {H['people']} 位病人"), ("60 輪", "每輪換一批病人來考")],
     "資料只有 100 位住院病人，不能直接拿去用在健檢。血紅素掉了也不一定是出血。",
     [("experiments/hb_risk.py", "資料表、模型與兩種切法"), ("experiments/hb_more_patients.py", "病人數與分數"), ("tests/test_hb_risk.py", "沒有用到未來或別人的資料")]),
    ("AI 找 SOP", "數值和怎麼處理由程式的規則決定。AI 只挑要看哪一段 SOP，畫面顯示那一段的原文。",
     "讓 AI 寫摘要，再用程式檢查。審查時試了一句「不屬於危急值，不需要立即通知」，檢查程式居然放行。",
     flow("一筆結果|規則先判斷", "AI 挑一段 SOP", "*程式確認|真的有這一段", "顯示整段原文", "醫檢師判斷|適不適用")
     + '<h3>SOP 問答，用固定題目測</h3>' + bars([("SOP 有寫：答對並附出處", E["yes"][0], f"{E['yes'][0]}／{E['yes'][1]}", ""), ("SOP 沒寫：說查不到", E["no"][0], f"{E['no'][0]}／{E['no'][1]}", "")], E["yes"][1]),
     [(f"{len(PICKS)}", "筆危急或變化過大的結果，AI 都挑到一段 SOP"), (f"{E['questions']}", "題 SOP 問題，一半是 SOP 沒寫的，每題問三次")],
     "AI 還是可能挑錯段落，所以畫面寫明由醫檢師判斷。示範的 SOP 只有 7 段，也是編的，SOP 多的時候要重新測。",
     [("sop.py", "挑段落、問答、核對原文"), ("tools/eval_llm.py", "固定題目"), ("tests/test_sop.py", "AI 亂回時怎麼辦")]),
    ("每天監控", "整批擋下來，通知資訊人員。數值本來就不對，叫醫檢師一筆一筆看也沒有用。",
     "只檢查每一筆的格式。下面三種壞資料格式都對，會全部收進來。",
     days(), [("3／3", "種壞資料，都擋下來"), (f"{M['false_alarms'][0]}／{M['false_alarms'][1]}", "批正常資料被誤擋"), ("0", "筆漏掉，資料修好後重跑")],
     "多少算異常是示範用的設定，要看院內平常的資料再調。現在會擋住並記下原因，通知和排程還沒接。",
     [("monitor.py", "整體的三個數字"), ("daily.py", "擋住、記錄、人工放行"), ("tests/test_daily.py", "擋住後修好，一筆不漏")]),
]
assert all(d["why"] for k, d in D.items() if k != "平常") and E["no"][0] == E["no"][1]

def diagram(label, height, boxes, lines):
    """boxes：（x, y, 樣式, 標題, 說明）；lines：（折線座標, 是否虛線）。"""
    out = [f'<div class="dia" tabindex="0" role="region" aria-label="{label}"><svg viewBox="0 0 1000 {height}" role="img" aria-label="{label}"><defs><marker id="m{height}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 10 5 0 10z" fill="#52606b"/></marker></defs>']
    out += [f'<polyline class="{"later" if later else "now"}" points="{pts}" marker-end="url(#m{height})"/>' for pts, later in lines]
    out += [f'<g class="{c}"><rect x="{x}" y="{y}" width="140" height="72" rx="9"/><text class="t" x="{x + 70}" y="{y + 31}" text-anchor="middle">{a}</text><text x="{x + 70}" y="{y + 53}" text-anchor="middle">{b}</text></g>' for x, y, c, a, b in boxes]
    return "".join(out) + "</svg></div>"


USE = diagram("醫檢師的操作流程：從待審清單點開一筆，判斷後放行、通知臨床或留住複檢；複檢結果回來後再審一次", 350,
    [(4, 124, "", "待審清單", "急的排最上面"), (184, 124, "", "打開一筆", "和上次比、看趨勢"), (364, 124, "key", "醫檢師判斷", "系統只給建議"),
     (584, 6, "", "放行", "危急值不能直接放"), (584, 124, "", "已通知臨床", "危急值"), (584, 242, "", "留住複檢", "懷疑檢體有問題"),
     (814, 65, "", "已處理", "按錯可以復原"), (814, 242, "", "輸入複檢結果", "原本那筆留著")],
    [("144,160 182,160", 0), ("324,160 362,160", 0), ("504,160 544,160 544,42 582,42", 0), ("504,160 582,160", 0), ("504,160 544,160 544,278 582,278", 0),
     ("724,42 768,42 768,101 812,101", 0), ("724,160 768,160 768,101 812,101", 0), ("724,278 812,278", 0), ("884,314 884,338 254,338 254,198", 0)])
ARCH = diagram("系統架構：LIS 的資料經過接收、每天檢查後存進資料庫，再由判斷規則與 AI 找到的 SOP 送到審核畫面", 240,
    [(4, 8, "out", "醫院的 LIS", "現在用模擬的"), (174, 8, "", "接收資料", "拿掉姓名、去重複"), (344, 8, "", "每天檢查", "看整批正不正常"), (514, 8, "", "檢驗資料庫", "新舊版本都留"), (684, 8, "key", "判斷規則", "和上一次比"), (854, 8, "", "審核畫面", "醫檢師使用"),
     (344, 150, "stop", "整批擋下來", "記下原因"), (514, 150, "", "SOP 文件", "示範用"), (684, 150, "", "AI 找 SOP", "只挑段落，不寫字")],
    [("144,44 172,44", 1), ("314,44 342,44", 0), ("484,44 512,44", 0), ("654,44 682,44", 1), ("824,44 852,44", 0), ("414,80 414,148", 0), ("654,186 682,186", 0), ("754,80 754,148", 0), ("824,186 924,186 924,82", 1)])
PARTS_OF = [("接收資料", "分批抓 LIS 的結果，拿掉姓名和身分證，斷線可以接著抓", "Python、SQLite", 1),
            ("每天檢查", "看整批的筆數、空值、危急值，不正常就不寫進資料庫", "Python", 6),
            ("判斷規則", "和上一次比，分成危急、變化過大、正常等六種", "Python API、SQL", 2),
            ("審核畫面", "急的排前面，醫檢師按放行或留住複檢", "HTML、JavaScript", 2),
            ("AI 找 SOP", "挑出這一筆該看哪一段，畫面顯示原文", "DeepSeek", 5),
            ("風險預測", "試做，預測血紅素會不會大幅下降，還沒放進畫面", "scikit-learn", 4)]
FLOW = [("先弄清楚問題", "誰會用、現在卡在哪裡、做錯會有什麼後果。", "手邊沒有醫檢師可以問，所以規則先查文獻，把要請醫檢師確認的地方列出來。"),
        ("決定規則和做法", "AI 可以列選項，要選哪個由我決定。", "姓名和身分證不進系統。報告更正後舊的要留。鉀 25 也要處理，不能當成打錯字。"),
        ("請 AI 寫程式和測試", "一次做一小塊，程式和測試一起寫。", f"照上面的表分開做，目前有 {M['tests']} 個自動測試。"),
        ("用資料實測", "先跑正常的，再故意弄壞，看它會不會出錯。", f"抓到一半斷線再接著抓，結果多存了 {P['twice_without']} 筆。"),
        ("照結果修改", "改完把這個錯誤寫成測試，以後再發生就會知道。", "用編號去掉重複的。之後在四個地方各斷線一次，都沒有多也沒有少。"),
        ("請多個 AI 交叉審查", "不同的模型各自想辦法弄壞它。問題要重跑得出來，才算數。", "第一輪 Opus、Sonnet、GPT 找到 11 個問題，修完再審一輪又找到 6 個，都是原本的測試沒抓到的。每個都修好並補了測試。最嚴重的是複檢結果會記到另一位病人名下。")]
STAGES = "".join(f"<li><h3>{a}</h3><p>{b}</p><p class=\"here\"><b>這個專案</b>{c}</p></li>" for a, b, c in FLOW)
CHANGED = [("報告更正", "模擬把 8.8 更正成 4.2，系統沒發現", "改用最後修改時間來抓，新舊兩份都留", 1),
           ("病歷號保護", "只做雜湊的話，4.6 秒就猜得回來", "加一把金鑰，放在 LIS 那邊", 1),
           ("查詢速度", f"300 萬筆全部比要 {ms(Q['all'])} 毫秒", f"只比今晚有驗的病人，再加索引，{ms(Q['index'])} 毫秒，結果一樣", 3),
           ("要不要用模型", f"換成沒看過的病人，分數從 {H['random']:.2f} 掉到 {H['patient']:.2f}，只看血紅素還有 {H['simple']:.2f}", "先不用，等有更多院內資料再試", 4),
           ("AI 寫摘要", "審查時放進一句「不屬於危急值，不需要立即通知」，檢查程式沒抓到", "不讓 AI 寫判斷，只讓它找 SOP，畫面顯示原文", 5),
           ("整批資料壞掉", "小數點跑掉時，每一筆的格式都還是對的", "多檢查整批的數字，不正常就整批擋下來", 6)]
SHORT = ["斷線後接著抓，不會重複，也不收姓名", "鉀 25 這種結果要怎麼處理，門檻怎麼選", f"從 {ms(Q['all'])} 毫秒改到 {ms(Q['index'])} 毫秒", "試過一個模型，目前不用", "AI 只挑段落，不寫判斷", "整批資料怪怪的就先擋下來"]
PARTS = "".join(f'''<details class="step" id="p{i}"><summary><h3><span>{i}</span>{name}</h3><small>{SHORT[i - 1]}</small></summary>
<div class="choose"><div class="mine"><h3>我的決定</h3><p>{mine}</p></div><div class="not"><h3>沒有這樣做</h3><p>{other}</p></div></div><div class="chart">{chart}</div>
<div class="check"><h3>測試結果</h3><dl>{"".join(f"<div><dt>{n}</dt><dd>{t}</dd></div>" for n, t in proof)}</dl><p class="limit"><b>還不能保證的</b>{limit}</p></div><div class="code">{code(*files)}</div></details>''' for i, (name, mine, other, chart, proof, limit, files) in enumerate(STEPS, 1))
table = lambda head, rows: "<table><thead><tr>" + "".join(f'<th scope="col">{h}</th>' for h in head) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f'<td data-h="{h}">{c}</td>' for h, c in zip(head, r)) + "</tr>" for r in rows) + "</tbody></table>"
BUILD = [("自動測試", f"{M['tests']} 個，包括門檻剛好在邊界、資料壞掉、抓到一半斷線"), ("故意把程式改壞", f"改了 {len(M['broken'])} 個地方，測試每次都有抓到"),
         ("用兩種方法算", f"{G['ready']:,} 組鉀的結果，SQL 和 pandas 各算一次，答案一樣"), ("實際操作一遍", "用瀏覽器跑過放行、複檢、斷線重試，手機版也試過")]
CSS = """:root{color-scheme:light;--ink:#17212b;--soft:#52606b;--line:#dfe6e9;--bg:#f4f7f7;--brand:#0b6b66;--pale:#e3f1ef;--red:#b3261e;--rose:#fdecea}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.65 "Segoe UI","Microsoft JhengHei","PingFang TC","Noto Sans TC",sans-serif}
h1,h2,h3,p,ol,ul,dl,dd{margin:0;padding:0}ol,ul{list-style:none}a{color:var(--brand)}:focus-visible{outline:3px solid #2b8fc4;outline-offset:2px}
.w{max-width:1080px;margin:auto;padding:0 24px}header{background:#fff;border-bottom:1px solid var(--line);padding:36px 0 28px}h1{font-size:34px;line-height:1.3;text-wrap:balance}header p{margin:8px 0 20px;color:var(--soft);max-width:44em}
.go{display:inline-flex;align-items:center;min-height:48px;padding:0 22px;border-radius:8px;background:var(--brand);color:#fff;font-weight:700;text-decoration:none;margin-right:18px}.more{display:inline-flex;align-items:center;min-height:48px}
.choose{display:grid;grid-template-columns:3fr 2fr;gap:14px;margin:16px 0 22px}.not{padding:14px 18px;border:1px solid var(--line);border-radius:10px}.not h3{color:var(--soft)}.not p{font-size:16px;line-height:1.6;color:var(--soft)}
.about{display:grid;grid-template-columns:1fr 1.15fr;gap:28px;align-items:center;margin-top:12px}.about p+p{margin-top:12px}.about img{display:block;width:100%;height:auto;border:1px solid var(--line);border-radius:8px}.dia{margin-top:16px;overflow-x:auto}.dia svg{max-width:none;min-width:760px}.dia rect{fill:#fff;stroke:#b9c7cc}.dia .t{font-size:17px;font-weight:700;fill:var(--ink)}.dia text{font-size:14px}.dia .key rect{fill:var(--brand);stroke:var(--brand)}.dia .key text{fill:#fff}.dia .stop rect{fill:var(--rose);stroke:#e5a39d}.dia .stop text{fill:var(--red)}.dia .out rect{stroke-dasharray:6 4}.dia polyline{stroke:var(--soft);stroke-width:1.8}.dia .later{stroke-dasharray:6 4}.lines{display:flex;gap:22px;font-size:15px;color:var(--soft)}.key.lines span:before{width:30px;height:0;border-radius:0;background:none;border-top:2px solid var(--soft);vertical-align:middle}.key.lines .b:before{border-top-style:dashed}.stages{margin-top:14px;counter-reset:n}.stages li{position:relative;counter-increment:n;padding:0 0 22px 52px}.stages li:before{content:counter(n);position:absolute;left:0;top:0;display:grid;place-items:center;width:32px;height:32px;border-radius:50%;background:var(--brand);color:#fff;font-weight:700}.stages li:not(:last-child):after{content:"";position:absolute;left:15px;top:38px;bottom:6px;width:2px;background:var(--line)}.stages h3{font-size:19px;color:var(--ink);line-height:32px}.here{margin-top:6px;color:var(--soft);font-size:16px}.here b{margin-right:10px;color:var(--brand)}
.trade{max-width:900px}.trade .key{display:flex;flex-wrap:wrap;gap:4px 22px;font-size:15px;margin-bottom:8px}.key span:before{content:"";display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:7px;background:var(--brand)}.key .u:before{background:#9aacb6}.pair{display:grid;grid-template-columns:200px 1fr 64px;grid-template-rows:auto auto;gap:2px 14px;padding:9px 10px;border-radius:8px;font-size:16px}.pair span{grid-row:1/3;align-self:center}.pair strong{grid-row:1/3;grid-column:3;align-self:center}.pair i{grid-column:2;display:flex;align-items:center;gap:8px;font-style:normal}.pair b{height:13px;border-radius:0 4px 4px 0;background:var(--brand)}.pair b.u{background:#9aacb6}.pair small{font-size:14px;line-height:1.2}.used{background:var(--pale)}.pair em{margin-left:8px;font-style:normal;font-weight:700;color:var(--brand)}
.limit{margin-top:16px;font-size:15.5px;color:var(--soft)}.limit b{margin-right:10px;color:var(--ink)}.code{margin-top:18px;border-top:1px solid var(--line)}details{border-bottom:1px solid var(--line)}summary{min-height:44px;padding:9px 0;cursor:pointer;font-size:15.5px}summary code{margin-right:12px;font-weight:700}code,pre{font-family:Consolas,"Cascadia Mono",Menlo,"Microsoft JhengHei",monospace;font-size:14px}pre{margin:0 0 14px;padding:14px 16px;max-height:440px;overflow:auto;background:var(--bg);line-height:1.55;border-radius:8px}
.step{scroll-margin-top:12px}.step>summary{display:flex;align-items:center;gap:6px 18px;min-height:64px;flex-wrap:wrap}.step>summary:before{content:"＋";width:18px;color:var(--brand);font-weight:700}.step[open]>summary:before{content:"－"}.step>summary::-webkit-details-marker{display:none}.step>summary h3{display:flex;align-items:center;gap:12px;width:230px;font-size:19px;color:var(--ink)}.step>summary h3 span{display:grid;place-items:center;width:30px;height:30px;border-radius:50%;background:var(--brand);color:#fff;font-size:16px}.step>summary small{flex:1 1 300px;font-size:16px;color:var(--soft)}.step[open]{padding-bottom:24px}td a,table:not(.days) td:first-child{white-space:nowrap}.build{margin-top:14px}.build dt{font-size:18px}.build{grid-template-columns:1fr 1fr}.gap{margin-top:24px}.breaks small{display:block;color:var(--soft);font-size:13.5px}header .flow{margin-top:26px}nav{margin:40px 0 0}nav h2{margin-bottom:14px}nav ol{display:grid;grid-template-columns:repeat(6,1fr);gap:22px;}nav a{position:relative;display:block;min-height:76px;padding:12px;border:1px solid var(--line);border-radius:10px;background:#fff;color:var(--ink);font-size:15px;line-height:1.35;font-weight:600;text-decoration:none}nav a:hover{border-color:var(--brand)}nav b{display:block;color:var(--brand);font-size:18px}
nav li{position:relative}nav li+li:before,.flow li+li:before{content:"→";position:absolute;left:-19px;top:50%;transform:translateY(-50%);color:var(--soft);font-weight:400}
section{margin:24px 0;padding:28px;background:#fff;border:1px solid var(--line);border-radius:14px;scroll-margin-top:12px}h2{display:flex;align-items:center;gap:12px;font-size:25px;line-height:1.3}h2 span{display:grid;place-items:center;width:36px;height:36px;border-radius:50%;background:var(--brand);color:#fff;font-size:18px}
h3{font-size:15px;color:var(--brand)}.mine{padding:14px 18px;background:var(--pale);border-radius:10px}.mine p{font-size:18px;font-weight:600;max-width:46em}.chart>*+*{margin-top:18px}
.flow{display:flex;gap:24px}.flow li{position:relative;flex:1;display:flex;flex-direction:column;justify-content:center;min-height:84px;padding:10px;border:1px solid #b9c7cc;border-radius:10px;text-align:center;font-size:15px;line-height:1.45;background:#fff}.flow .key{background:var(--brand);border-color:var(--brand);color:#fff;font-weight:700}.flow .stop{background:var(--rose);border-color:#e5a39d;color:var(--red)}
.row{display:grid;grid-template-columns:230px minmax(0,1fr) 110px;gap:14px;align-items:center;min-height:38px;font-size:16px}.row i{display:block;height:18px}.row i b{display:block;height:100%;background:var(--brand);border-radius:0 4px 4px 0}.dim i b{background:#9aacb6}.row strong{font-variant-numeric:tabular-nums}
.note{color:var(--soft);font-size:16px;max-width:50em}svg{display:block;width:100%;max-width:640px;height:auto}svg text{font-size:13px;fill:var(--soft)}svg .name{fill:var(--ink);font-weight:600}.grid{stroke:var(--line)}polyline{fill:none;stroke-width:2.5}polyline.main{stroke:var(--brand)}polyline.base{stroke:#7b8d97;stroke-dasharray:6 4}circle.main{fill:var(--brand)}circle.base{fill:#7b8d97}
table{width:100%;border-collapse:collapse;font-size:16px}th,td{padding:10px 12px;text-align:left;border-bottom:1px solid var(--line);font-variant-numeric:tabular-nums}thead th{font-size:14px;color:var(--soft)}.bad{background:var(--rose);color:var(--red);font-weight:700}.hold{color:var(--red);font-weight:700}.ok{color:var(--brand);font-weight:700}
.check{margin-top:22px;padding-top:18px;border-top:1px solid var(--line)}dl{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-top:6px}dt{font-size:24px;font-weight:700;line-height:1.3}dd{color:var(--soft);font-size:15px}
.breaks{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:16px}.breaks li{padding:12px;border-radius:8px;background:var(--pale);font-size:15px;line-height:1.4}.breaks li:before{content:"✓ 抓到";display:block;font-size:13px;font-weight:700;color:var(--brand)}section>p{margin-top:10px}section>table{margin-top:12px}
footer{padding:8px 0 48px;color:var(--soft);font-size:14px}
@media(max-width:760px){.choose,.about{grid-template-columns:minmax(0,1fr)}.pair{grid-template-columns:minmax(0,1fr) auto}.pair span{grid-row:1}.pair strong{grid-row:1;grid-column:2}.pair i{grid-column:1/3}.w{padding:0 16px}h1{font-size:27px}nav ol{grid-template-columns:repeat(2,1fr);gap:10px}nav li:before{display:none}section{padding:20px 16px}.flow{flex-direction:column;gap:26px}.flow li{min-height:56px}.flow li+li:before{content:"↓";left:50%;top:-14px;transform:translate(-50%,-50%)}.row{grid-template-columns:minmax(0,1fr) auto;gap:2px 10px;padding:6px 0}.row i{grid-row:2;grid-column:1/3}dl,.build{grid-template-columns:1fr;gap:10px}.breaks{grid-template-columns:1fr 1fr}svg text{font-size:16px}
.days th,.days td{padding:8px 5px;font-size:14px}table:not(.days) thead{position:absolute;clip-path:inset(50%)}table:not(.days) tr{display:block;padding:10px 0;border-bottom:1px solid var(--line)}table:not(.days) td{display:block;border:0;padding:2px 0}table:not(.days) td:first-child{font-weight:700}table:not(.days) td+td:before{content:attr(data-h)"：";color:var(--soft)}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}"""
Path("how.html").write_text(f"""<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex"><link rel="icon" href="data:,">
<title>專案說明：檢驗結果審核工作台</title><style>{CSS}</style></head><body>
<header><div class="w"><h1>檢驗結果審核工作台</h1><p>醫檢師發報告前，用它檢查鉀離子的結果合不合理。</p>
<a class="go" href="index.html">打開審核工作台</a><a class="more" href="https://github.com/hh123456tw/delta-check-demo">在 GitHub 看程式碼</a></div></header>
<main class="w"><section id="about"><h2>這個專案在做什麼</h2><div class="about"><div><p>鉀太高或太低可能危及生命。但數字突然變很多，也可能是抽血、檢體或標籤出了問題，不一定是病人真的變化。</p>
<p>這個工作台會拿病人上一次的結果來比，把需要注意的排在前面，並說明原因。要放行還是複檢，由醫檢師決定。</p>
<p>資料來自公開的去識別化住院資料 MIMIC-IV Demo，共 100 位病人。</p></div><a href="index.html"><img src="product-first.png" width="1280" height="800" alt="審核工作台畫面：左邊是待審清單，右邊是這一筆的結果、趨勢和建議"></a></div></section>
<section id="use"><h2>醫檢師怎麼用</h2>{USE}</section>
<section id="parts"><h2>系統架構</h2><p class="key lines"><span class="a">已經會動</span><span class="b">還沒接</span></p>{ARCH}{table(["部分", "做什麼", "用什麼", "細節"], [(a, b, c, f'<a href="#p{k}">看細節</a>') for a, b, c, k in PARTS_OF])}
<p class="note">網頁上的資料和 AI 挑的 SOP 是事先產生好的。LIS 的格式和連線方式要看院內怎麼提供，所以先用模擬的介面把前後做好。</p></section>
<section id="flow"><h2>我的開發流程</h2><ol class="stages">{STAGES}</ol></section>
<section id="decisions"><h2>做的時候改過的決定</h2>{table(["項目", "測到什麼", "最後怎麼做", "細節"], [(a, b, c, f'<a href="#p{k}">看細節</a>') for a, b, c, k in CHANGED])}</section>
<section id="build"><h2>怎麼確認 AI 寫的程式沒問題</h2><dl class="build">{"".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in BUILD)}</dl></section>
<section id="steps"><h2>各部分的細節和程式</h2>
{PARTS}</section>
</main>
<footer id="sources"><div class="w"><p>門檻：<a href="https://pmc.ncbi.nlm.nih.gov/articles/PMC7755783/">Hong et al., 2020, J Clin Lab Anal 34:e23550</a>，表 2（±1.2 mEq/L）、表 3（RCV 99%，17.55%）。危急值：<a href="https://www.childrensmn.org/Manuals/Lab/chemistry/potassium-(k).pdf">明尼蘇達兒童醫院檢驗手冊</a>。</p><p>標籤貼錯是模擬：把這次結果換成另一位病人的，每輪 100 筆，跑 300 輪。</p><p>檢驗資料：<a href="https://physionet.org/content/mimic-iv-demo/2.2/">MIMIC-IV Clinical Database Demo 2.2</a>（100 位住院病人，已去識別化，ODbL 1.0）。示範用途，未用於臨床。</p></div></footer><script>const open=()=>{{const d=document.querySelector(location.hash||"#none");if(d?.matches("details")){{d.open=true;d.scrollIntoView()}}}};addEventListener("hashchange",open);open();document.querySelectorAll('a[href^="#p"]').forEach(a=>a.addEventListener("click",()=>setTimeout(open)))</script></body></html>
""", encoding="utf-8")
print("how.html")
