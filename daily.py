"""每天跑一次：抓新資料、檢查格式、看整體。異常就擋住整批，不寫入、不移動 checkpoint、不刪來源，記下原因等人處理。"""
from monitor import alerts
from pipeline import BadFormat, mark, pending, save

LOG = "CREATE TABLE IF NOT EXISTS daily_log (at TEXT DEFAULT CURRENT_TIMESTAMP, status TEXT, rows INTEGER, reasons TEXT)"


def daily(db, source, usual, accept=False):
    """accept：有人查過、確定資料沒錯，才放行被擋住的這一批。"""
    db.execute(LOG)
    try:
        rows = pending(db, source)
        reasons = alerts(rows, usual)
    except BadFormat as e:
        rows, reasons, accept = [], [str(e)], False  # 格式不對不能硬放行
    held = bool(reasons) and not accept
    status = "暫停使用" if held else "人工放行" if reasons else "正常"
    with db:  # 資料、checkpoint、紀錄一起成功或一起取消；中途斷線就當這次沒跑過
        if not held:
            save(db, rows)
            if rows:
                mark(db, rows)
        db.execute("INSERT INTO daily_log (status, rows, reasons) VALUES (?, ?, ?)", (status, len(rows), "；".join(reasons)))
    return status, reasons
