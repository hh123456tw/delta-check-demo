"""開本機伺服器（含 API），實際操作兩頁並截圖。從專案根目錄執行：python -m tools.check_site；後面加網址就改成檢查線上版。"""
import json
import re
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

import rules
from api.check import handler


class Local(handler, SimpleHTTPRequestHandler):
    do_GET = SimpleHTTPRequestHandler.do_GET
    log_message = lambda *a: None


ThreadingHTTPServer.request_queue_size = 128  # 預設 5，清單一次送 24 筆時 Windows 會拒絕連線
server = ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: Local(*a, directory="."))
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = sys.argv[1] if len(sys.argv) > 1 else f"http://127.0.0.1:{server.server_port}/"
cases = json.loads(re.search(r"^const DATA=(.*);$", Path("index.html").read_text(encoding="utf-8"), re.M)[1])["cases"]


def want(body):
    """這一筆該出現在哪一組，直接問 rules.py。"""
    try:
        got = rules.check(body)
    except rules.BadInput:
        return "資料有問題"
    return "危急值" if got["critical"] else {"紅": "變化過大", "黃": "變化偏大", "綠": "變化正常"}.get(got["delta"], "無法比較")


GROUPS = """()=>{const o={};let g;for(const e of document.getElementById('rows').children){if(e.className==='group')g=e.querySelector('b').textContent;else(o[g]??=[]).push(e.dataset.id)}return o}"""
CONTRAST = """()=>{const rgb=s=>(s.match(/[\\d.]+/g)||[]).map(Number),lum=c=>{const f=c.slice(0,3).map(v=>(v/=255)<=.03928?v/12.92:((v+.055)/1.055)**2.4);return .2126*f[0]+.7152*f[1]+.0722*f[2]};
const bad=[];for(const e of document.querySelectorAll('body *')){if(![...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())||!e.getClientRects().length||e.closest('svg,script,style'))continue;
let p=e,bg;while(p){const c=rgb(getComputedStyle(p).backgroundColor);if(c.length<4||c[3]>0){bg=c;break}p=p.parentElement}bg=bg||[255,255,255];
const a=lum(rgb(getComputedStyle(e).color)),b=lum(bg),r=(Math.max(a,b)+.05)/(Math.min(a,b)+.05);if(r<4.5)bad.push([e.textContent.slice(0,20),r.toFixed(2)])}return bad}"""
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    errors, outside = [], []

    def tab(width=1280, height=800):
        g = b.new_context(viewport={"width": width, "height": height}).new_page()
        g.on("pageerror", lambda e: errors.append(str(e)))
        g.on("request", lambda r: None if r.url.startswith((BASE, "data:", "file:")) else outside.append(r.url))
        return g

    def ready(g):
        g.locator("#net", has_text=re.compile("^檢查服務正常$")).wait_for(state="attached")

    def fits(g, name):
        for w in (375, 768, 1024, 1280, 1920):
            g.set_viewport_size({"width": w, "height": 800})
            assert g.evaluate("document.documentElement.scrollWidth<=innerWidth"), f"{name} {w} 超出寬度"
        g.set_viewport_size({"width": 1280, "height": 800})

    # 清單載入：每一筆的分組要和 rules.py 算的相同，六種結果都有
    g = tab()
    g.goto(BASE + "index.html")
    ready(g)
    expect = {}
    for c in cases:
        expect.setdefault(want(c["body"]), []).append(c["id"])
    groups = g.evaluate(GROUPS)
    assert groups == expect and len(groups) == 6, (groups, expect)
    assert list(groups)[:2] == ["危急值", "資料有問題"]
    print({k: len(v) for k, v in groups.items()})
    g.screenshot(path="product-first.png")
    assert not g.evaluate(CONTRAST), g.evaluate(CONTRAST)

    # 每一種點開看細節
    row = lambda i: g.locator(f'.row[data-id="{i}"]')
    act = lambda t: g.locator(f'[data-act="{t}"]')
    ALLOW = {"危急值": ["已通知", "留住複檢"], "資料有問題": ["留住複檢"], "變化過大": ["留住複檢", "放行", "已通知"]}
    for name, ids in groups.items():
        row(ids[0]).click()
        assert ids[0] in g.inner_text("#info .who")
        if name == "危急值":
            odd = next(c["id"] for c in cases if (c["body"]["current"] or 0) > rules.ODD)
            row(odd).click()
            assert "抗凝血劑" in g.inner_text(".verdict h2") and g.inner_text(".verdict .main") == "留住複檢" and g.locator(".also").count() == 0
            row(ids[0]).click()
        shown = g.eval_on_selector_all("[data-act]", "a=>a.map(x=>x.dataset.act)")
        assert shown == ALLOW.get(name, ["放行", "留住複檢"]), (name, shown)
        for key, a in (("1", "放行"), ("3", "已通知")):  # 畫面沒有的動作，鍵盤也不能做
            if a not in shown:
                row(ids[0]).click()
                g.keyboard.press(key)
                assert g.evaluate(GROUPS) == groups and ids[0] in g.inner_text("#lastSay"), (name, a)
        assert not g.evaluate(CONTRAST), (name, g.evaluate(CONTRAST))
    hemo = next(c for c in cases if c["id"] in groups["變化過大"] and "溶血" in (c["note"] or ""))
    row(hemo["id"]).click()
    g.locator("summary").click()
    assert "hemolysis" in g.inner_text("#info").lower()
    assert '"delta": "紅"' in g.inner_text("#info pre")
    g.locator("summary").click()
    g.mouse.move(5, 790)
    g.screenshot(path="product-detail.png")

    # 危急又變化過大，要多提醒確認檢體；只有危急的不用
    for c in cases:
        if c["id"] in groups["危急值"]:
            row(c["id"]).click()
            assert g.locator(".also").count() == (rules.check(c["body"])["delta"] == "紅" and not rules.check(c["body"])["suspect"]), c["id"]

    # 審核、復原、重新整理後還在
    green = groups["變化正常"][0]
    row(green).click()
    act("放行").click()
    assert g.evaluate(GROUPS)["已處理"] == [green] and "已放行" in g.inner_text("#lastSay")
    assert groups["危急值"][0] in g.inner_text("#info .who"), "處理完要跳到最急的一筆"
    row(green).click()
    assert "已處理：放行" in g.inner_text("#state")
    g.reload()
    ready(g)
    assert g.evaluate(GROUPS)["已處理"] == [green]
    row(green).click()
    g.click("#undo")
    assert g.evaluate(GROUPS) == groups
    row(groups["資料有問題"][0]).click()
    act("留住複檢").click()
    g.click("#undoLast")
    assert g.evaluate(GROUPS) == groups

    # 只用鍵盤：選下一筆、危急值按 1 被擋、按 3 記已通知並跳到下一筆、Z 復原
    g.reload()
    ready(g)
    g.keyboard.press("ArrowDown")
    second = groups["危急值"][1]
    assert g.evaluate("document.activeElement.dataset.id") == second
    g.keyboard.press("1")
    assert "已處理" not in g.evaluate(GROUPS) and "危急值不能直接放行" in g.inner_text("#lastSay")
    g.keyboard.press("3")
    assert g.evaluate(GROUPS)["已處理"] == [second]
    g.keyboard.press("z")
    assert g.evaluate(GROUPS) == groups
    g.keyboard.press("Tab")
    while g.evaluate("document.activeElement.dataset.act") != "留住複檢":
        g.keyboard.press("Tab")
    g.keyboard.press("Enter")
    assert g.evaluate("document.activeElement.dataset.id") == groups["危急值"][0]
    g.keyboard.press("z")
    assert g.evaluate(GROUPS) == groups

    # 留住複檢：進「等複檢」，複檢結果另存一筆，和上次可信的比，原本的 25 留著
    r = tab()
    r.goto(BASE + "index.html")
    ready(r)
    odd = next(c["id"] for c in cases if (c["body"]["current"] or 0) > rules.ODD)
    r.click(f'.row[data-id="{odd}"]')
    assert "疑似錯誤" in r.inner_text(".who") and "25 疑似錯誤" in r.text_content(".trend svg")
    r.click('[data-act="留住複檢"]')
    assert r.evaluate(GROUPS)["等複檢"] == [odd] and "已處理" not in r.evaluate(GROUPS)
    r.click(f'.row[data-id="{odd}"]')
    r.click("#redo")
    assert r.input_value("[name=previous]") == "4.2"
    r.fill("[name=current]", "4.3")
    r.click("#form .main")
    r.locator("#dlg").wait_for(state="hidden")
    for _ in range(2):  # 重新整理後也一樣
        now = r.evaluate(GROUPS)
        assert now["已處理"] == [odd] and f"{odd} 複檢" in now["變化正常"] and "等複檢" not in now
        r.reload()
        ready(r)
    r.click(f'.row[data-id="{odd} 複檢"]')
    assert "原本的 25 留著備查" in r.inner_text(".who") and "不提醒" in r.inner_text(".verdict h2")
    r.click(f'.row[data-id="{odd}"]')
    assert r.locator("#undo").count() == 0
    r.keyboard.press("z")
    assert r.evaluate(GROUPS)["已處理"] == [odd]

    # 手動輸入：拒收不加入，通過才加入；內容不會被當成 HTML
    def fill(now, prev="", hours="", unit="mEq/L"):
        for k, v in (("current", now), ("previous", prev), ("hours", hours)):
            g.fill(f"[name={k}]", v)
        g.select_option("[name=unit]", unit)
        g.keyboard.press("Tab")
        g.click("#form .main")

    g.click("#add")
    for args, words in ((("",), "這次結果沒有數值"), (("5.8", "4.3"), "相隔時數沒有數值"), (("<b>x",), "要是數字"), (("4.2", "", "", "mg/dL"), "單位要是")):
        fill(*args)
        g.locator("#formSay", has_text=words).wait_for()
    assert g.evaluate(GROUPS) == groups
    fill("6.9", "6.8", "12")
    g.locator("#dlg").wait_for(state="hidden")
    assert "手動 1" in g.evaluate(GROUPS)["危急值"] and "立即通知" in g.inner_text(".verdict h2")
    g.click("#add")
    g.keyboard.press("Escape")
    assert not g.evaluate("document.getElementById('dlg').open")
    fits(g, "工作台")

    # 相關 SOP：顯示整段原文；連不到檢查服務時不能出現
    s = tab()
    s.goto(BASE + "index.html")
    ready(s)
    with_sop = [c for c in cases if c.get("sop")]
    assert len(with_sop) == 10
    for c in with_sop:
        s.click(f'.row[data-id="{c["id"]}"]')
        assert all(text in s.inner_text(".ai") for text in c["sop"]), c["id"]

    # 斷線：沒有燈號、不能放行；接回來後可以重試
    off = tab()
    off.route("**/api/check", lambda r: r.abort())
    off.goto(BASE + "index.html")
    off.wait_for_selector("#alert:not([hidden])")
    off.click(f'.row[data-id="{with_sop[0]["id"]}"]')
    assert off.locator(".ai").count() == 0
    assert list(off.evaluate(GROUPS)) == ["還沒檢查"] and off.locator(".pill.紅,.pill.黃,.pill.綠,.pill.crit").count() == 0
    assert off.eval_on_selector_all("[data-act]", "a=>a.map(x=>x.dataset.act)") == ["留住複檢"]
    off.keyboard.press("Tab")
    off.locator(".row").first.focus()
    off.keyboard.press("1")
    assert list(off.evaluate(GROUPS)) == ["還沒檢查"]
    off.keyboard.press("3")
    assert list(off.evaluate(GROUPS)) == ["還沒檢查"], "沒檢查的被記成已通知"
    off.unroute("**/api/check")
    off.click("#retry")
    ready(off)
    assert off.evaluate(GROUPS) == groups and off.is_hidden("#alert")
    # 只有一筆連不到：提示只能說那一筆
    part, seen = tab(), []
    part.route("**/api/check", lambda r: r.abort() if r.request.post_data == (seen or seen.append(r.request.post_data) or seen)[0] else r.continue_())
    part.goto(BASE + "index.html")
    part.wait_for_selector("#alert:not([hidden])")
    say = part.inner_text("#alert")
    assert "1 筆" in say and "畫面上只有原始數值" not in say and part.locator(".pill.crit").count(), say
    # 閃斷一次：自動再試，不用人按
    blip, cut = tab(), []
    blip.route("**/api/check", lambda r: r.continue_() if len(cut) >= 3 else (cut.append(1), r.abort()))
    blip.goto(BASE + "index.html")
    ready(blip)
    assert len(cut) == 3 and blip.evaluate(GROUPS) == groups
    local = tab()
    local.goto(Path("index.html").resolve().as_uri())
    local.wait_for_selector("#alert:not([hidden])")

    # 手機：清單、點進細節、上一頁回清單
    m = tab(375, 812)
    m.goto(BASE + "index.html")
    ready(m)
    m.screenshot(path="product-mobile.png", full_page=True)
    m.locator(f'.row[data-id="{hemo["id"]}"]').click()
    assert m.is_visible("#info") and m.is_hidden(".queue")
    assert m.evaluate("document.documentElement.scrollWidth<=innerWidth")
    m.screenshot(path="product-mobile-detail.png")
    m.click("#back")
    m.wait_for_selector(".queue", state="visible")

    # 取消複檢後，慢回來的結果不能記到別筆（多 agent 審查找到的）
    s = b.new_page()
    s.goto(g.url)
    ready(s)
    first, second = s.eval_on_selector_all(".row", "r=>r.slice(0,2).map(x=>x.dataset.id)")
    s.evaluate("real=window.fetch;window.fetch=(...a)=>new Promise(r=>setTimeout(r,900)).then(()=>real(...a))")
    for i in (first, second):
        s.click(f'.row[data-id="{i}"]')
        s.click('[data-act="留住複檢"]')
        s.click(f'.row[data-id="{i}"]')
        s.click("#redo")
        if i == first:
            s.fill("[name=current]", "4.4")
            s.keyboard.press("Enter")
            s.click("#cancel")
    s.wait_for_timeout(1500)
    assert s.locator("#dlg[open]").count() == 1 and s.locator(".row").count() == 24
    s.fill("[name=current]", "4.5")
    s.keyboard.press("Enter")
    s.wait_for_selector("#dlg", state="hidden")
    assert s.locator(".row").count() == 25 and second in s.inner_text(".who")
    s.close()

    # 連點兩下只能處理一筆，不能連下一筆也記成已通知（第二輪審查找到的）
    s = b.new_page()
    s.goto(g.url)
    ready(s)
    s.dblclick('[data-act="已通知"]')
    assert len(s.evaluate("order")) == 1
    s.close()

    # 說明頁
    g.click("a[href='how.html']")
    g.wait_for_selector("#p6")
    assert not g.evaluate(CONTRAST), g.evaluate(CONTRAST)
    fits(g, "總結頁")
    for h in g.eval_on_selector_all("a[href^='#']", "a=>a.map(x=>x.getAttribute('href'))"):
        assert g.locator(h).count() == 1, h
    assert g.locator(".mine").count() == g.locator(".check").count() == g.locator(".not").count() == g.locator(".limit").count() == 6
    g.screenshot(path="how-first.png")
    g.click("#decisions a[href='#p4']")
    assert g.evaluate("document.querySelector('#about img').naturalWidth") > 0
    assert g.locator("#p4[open]").count() == 1 and g.locator("details[open]").count() == 1
    for i in (1, 2, 3, 5, 6):
        g.click(f"#p{i} > summary")
    assert g.locator(".step[open]").count() == 6 and not g.evaluate(CONTRAST), g.evaluate(CONTRAST)
    for d in g.locator(".code details").all():
        d.locator("summary").click()
        assert d.locator("pre").inner_text().strip()
    fits(g, "總結頁展開程式")
    for page in ("index.html", "how.html"):
        for link in set(re.findall(r'href="(?!https?:|data:|\$)([^"#]+)', Path(page).read_text(encoding="utf-8"))):
            assert Path(link).exists(), (page, link)
    g.click("a.go")
    ready(g)
    assert not errors and not outside, (errors, outside)
    b.close()
print("清單分組、6 種結果、審核與復原、鍵盤、手動輸入、斷線重試、手機、連結、對比、寬度：通過")
