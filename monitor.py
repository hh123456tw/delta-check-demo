"""第二關：一批資料整體的樣子。每一筆格式都對，整體還是可能出事。"""
from rules import critical


def report(rows):
    values = [r[4] for r in rows if r[4] is not None]
    return {"筆數": len(rows), "缺值比例": 1 - len(values) / len(rows) if rows else None,
            "危急比例": sum(map(critical, values)) / len(values) if values else None}


# 示範用的界線，上線前用院內平常的資料重新訂
FEW, MANY, MISSING, CRITICAL = 0.5, 2, 0.05, 0.05


def alerts(rows, usual):
    """usual：平常一批幾筆。回傳要人來看的原因；空清單就是正常。"""
    r, out = report(rows), []
    if not FEW * usual <= r["筆數"] <= MANY * usual:
        out.append(f"收到 {r['筆數']} 筆，平常約 {usual} 筆")
    if rows and r["缺值比例"] > MISSING:
        out.append(f"{r['缺值比例']:.0%} 沒有數值")
    if r["危急比例"] is not None and r["危急比例"] > CRITICAL:
        out.append(f"危急值占 {r['危急比例']:.0%}")
    return out
