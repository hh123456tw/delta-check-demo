"""燈號與危急值的規則。練習程式和 API 共用這一份。"""

RED = 1.2             # 差值（mEq/L）；Hong 2020 Table 2，該院住院規則
YELLOW = 17.55        # 變化百分比；Hong 2020 Table 3，RCV 99%
HOURS = 72            # 上一次超過這個時數就不比（練習用的設定，不是文獻值）
LOW, HIGH = 2.5, 6.5  # 危急值；明尼蘇達兒童醫院檢驗手冊（鉀）：低於 2.5 或高於 6.5
ODD = 20              # 超過就懷疑檢體混到含鉀的抗凝血劑（練習用的設定，上線前由醫檢師核定）
UNITS = ("mEq/L", "mmol/L")  # 鉀的這兩個單位數值相同


class BadInput(ValueError):
    pass


def light(prev, now):
    diff = round(abs(now - prev), 2)  # 避免 1.2 被算成 1.1999
    if diff >= RED:
        return "紅"
    return "黃" if diff / prev * 100 > YELLOW else "綠"


def critical(value):
    return value < LOW or value > HIGH


def number(data, name, top):
    value = data.get(name)
    if value is None:
        raise BadInput(f"{name} 沒有數值，不能當成 0")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BadInput(f"{name} 要是數字")
    if not 0 < value <= top:  # NaN 也會在這裡被擋下
        raise BadInput(f"{name} 要大於 0，而且不超過 {top}")
    return value


def check(data):
    """檢查一筆鉀離子結果；資料有問題就丟 BadInput，不猜。"""
    if not isinstance(data, dict):
        raise BadInput("要傳一個 JSON 物件")
    if data.get("unit") not in UNITS:
        raise BadInput(f"unit 要是 {' 或 '.join(UNITS)}")
    now = number(data, "current", 1_000_000)
    if data.get("previous") is None:
        delta, why = None, "沒有上一次，不比較"
    else:
        try:
            prev, hours = number(data, "previous", 1_000_000), number(data, "hours", 1_000_000)
        except BadInput as e:
            if not critical(now):
                raise
            prev, wrong = None, e  # 上一次的資料壞掉，不能連這次的危急值也藏起來
        if prev is None:
            delta, why = None, f"上一次的資料有問題（{wrong}），不比較"
        elif prev > ODD:
            delta, why = None, f"上一次超過 {ODD}，那次的檢體要先確認，不比較"
        elif hours > HOURS:
            delta, why = None, f"上一次超過 {HOURS} 小時，不比較"
        else:
            delta = light(prev, now)
            why = f"和上次差 {abs(now - prev):.1f}，變化 {abs(now - prev) / prev * 100:.1f}%"
    danger, odd = critical(now), now > ODD
    if odd:
        why = f"超過 {ODD}，可能混到含鉀的抗凝血劑，或是輸入錯誤。{why}"
    action = ("立即處理，先確認抗凝血劑" if odd else "立即通知" if danger else
              {"紅": "先暫停發報告，檢查檢體", "黃": "發報告前多看一眼"}.get(delta, "不提醒"))
    return {"critical": danger, "suspect": odd, "delta": delta, "reason": why, "action": action}
