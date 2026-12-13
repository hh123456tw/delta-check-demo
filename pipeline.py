"""批次：從模擬的 LIS 分批抓鉀離子結果。看最後修改時間續抓；更正後的新版本另存一列，舊的留著。"""
import csv
import gzip
import secrets
import sqlite3
from datetime import datetime

from deidentify import code
from delta import POTASSIUM
from rules import UNITS

SIZE = 500
TABLES = """
CREATE TABLE IF NOT EXISTS result (id INTEGER, changed TEXT, patient TEXT, time TEXT, value REAL, unit TEXT, PRIMARY KEY (id, changed));
CREATE TABLE IF NOT EXISTS checkpoint (changed TEXT);
CREATE VIEW IF NOT EXISTS latest AS SELECT * FROM result r WHERE changed = (SELECT MAX(changed) FROM result WHERE id = r.id);
"""


class Broken(Exception):
    """模擬連線中斷。"""


class BadFormat(ValueError):
    """LIS 給的格式和約定不同。整次停下，什麼都不寫。"""


def check_format(row):
    if len(row) != 6:
        raise BadFormat(f"應該有 6 欄，收到 {len(row)} 欄")
    number, changed, patient, time, value, unit = row
    if not isinstance(number, int) or not changed or not patient:
        raise BadFormat("缺少編號、修改時間或病人代碼")
    try:
        datetime.strptime(time, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        raise BadFormat(f"編號 {number}：採檢時間看不懂") from None
    if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))):
        raise BadFormat(f"編號 {number}：數值不是數字")
    if unit not in UNITS:
        raise BadFormat(f"編號 {number}：單位是 {unit or '空的'}，應該是 {' 或 '.join(UNITS)}")


def lis(key, path="data/labevents.csv.gz"):
    """模擬 LIS 那一側：金鑰只在這裡用，送出去的只有代碼。storetime 當最後修改時間，沒有就用採檢時間。"""
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        return [(int(r["labevent_id"]), r["storetime"] or r["charttime"], code(r["subject_id"], key), r["charttime"], float(r["valuenum"]) if r["valuenum"] else None, r["valueuom"])
                for r in csv.DictReader(f) if r["itemid"] == POTASSIUM]


def pending(db, source):
    """檢查格式，回傳 checkpoint 之後改過的。"""
    for row in source:  # 全部看過才開始寫
        check_format(row)
    db.executescript(TABLES)
    last = db.execute("SELECT MAX(changed) FROM checkpoint").fetchone()[0] or ""
    return sorted((r for r in source if r[1] >= last), key=lambda r: (r[1], r[0]))  # 用 >=：同一秒可能還有沒抓到的，重複的靠主鍵擋


def run(db, source, break_at=None):
    """分批寫入。break_at：第幾批寫完資料、還沒記 checkpoint 時斷線。"""
    todo = pending(db, source)
    for n, i in enumerate(range(0, len(todo), SIZE), 1):
        batch = todo[i:i + SIZE]
        db.executemany("INSERT INTO result VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING", batch)
        db.commit()
        if n == break_at:
            raise Broken(f"第 {n} 批寫完資料後斷線")
        db.execute("INSERT INTO checkpoint VALUES (?)", (batch[-1][1],))
        db.commit()


if __name__ == "__main__":
    source, db = lis(secrets.token_bytes(32)), sqlite3.connect(":memory:")
    try:
        run(db, source, break_at=4)
    except Broken as e:
        print(e)
    run(db, source)
    total, unique = db.execute("SELECT COUNT(*), COUNT(DISTINCT id) FROM result").fetchone()
    print(f"來源 {len(source)} 筆；續抓後存了 {total} 筆；漏掉 {len(source) - unique}，重複 {total - unique}")
    print("資料庫裡的病人長這樣：", db.execute("SELECT patient FROM result").fetchone()[0], "，共", db.execute("SELECT COUNT(DISTINCT patient) FROM result").fetchone()[0], "人")
    old = next(r for r in source if r[4] and r[4] > 6.9)
    source.append((old[0], "2999-01-01 00:00:00", *old[2:4], 4.2, old[5]))
    run(db, source)
    print("更正後，目前的值", db.execute("SELECT value FROM latest WHERE id = ?", (old[0],)).fetchone()[0], "；保留的版本", [v for v, in db.execute("SELECT value FROM result WHERE id = ? ORDER BY changed", (old[0],))])
