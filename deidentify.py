"""去識別化：拿掉姓名與身分證字號，病歷號換成代碼，生日換成年齡。金鑰只放在 LIS 那一側。"""
import hashlib
import hmac
from datetime import date

KEEP = ("sex", "time", "item", "value", "unit")  # 只列要留的；LIS 以後多給欄位也不會跟著進來


def code(record_no, key):
    """同一個病歷號永遠得到同一個代碼；沒有金鑰就不能用猜的算回來。"""
    if len(key) < 32:
        raise ValueError("金鑰至少要 32 個位元組")
    if not record_no.strip():
        raise ValueError("沒有病歷號，認不出是誰，不能收")
    return hmac.new(key, record_no.strip().encode(), hashlib.sha256).hexdigest()[:16]


def age(birthday, time):
    born, day = date.fromisoformat(birthday), date.fromisoformat(time[:10])
    years = day.year - born.year - ((day.month, day.day) < (born.month, born.day))
    if years < 0:
        raise ValueError("生日晚於採檢日")
    return years


def clean(row, key):
    return {"patient": code(row["record_no"], key), "age": age(row["birthday"], row["time"]), **{k: row[k] for k in KEEP}}
