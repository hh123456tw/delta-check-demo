"""風險預測：看目前的檢驗，預測 72 小時內血紅素會不會掉 2 g/dL 以上。資料：MIMIC-IV Demo，100 位住院病人。"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HB, HOURS, DROP = "51222", 72, 2.0
OTHERS = {"血小板": "51265", "白血球": "51301", "INR": "51237", "尿素氮": "51006", "肌酸酐": "50912"}


def table(path="data/labevents.csv.gz"):
    """每次驗血紅素一列：當下看得到的數值，加上 72 小時內有沒有掉。之後沒再驗的不知道答案，不收。"""
    d = pd.read_csv(path, dtype={"itemid": str}, low_memory=False)
    d = d[d.valuenum.notna()].assign(t=lambda x: pd.to_datetime(x.charttime)).sort_values("labevent_id")
    take = lambda item: d[d.itemid == item].drop_duplicates(["subject_id", "t"], keep="last").sort_values("t")[["subject_id", "t", "valuenum"]]
    x = take(HB).rename(columns={"valuenum": "血紅素"})
    by = x.groupby("subject_id")
    gap = by.t.diff().dt.total_seconds() / 3600
    x["和上次差"] = by["血紅素"].diff().where(gap <= HOURS)
    for name, item in OTHERS.items():  # 只拿當下或之前 72 小時內的，不看未來
        x = pd.merge_asof(x, take(item).rename(columns={"valuenum": name}), on="t", by="subject_id", tolerance=pd.Timedelta(hours=HOURS))
    x["y"] = np.nan
    for _, g in x.groupby("subject_id"):
        t, v = g.t.values, g["血紅素"].values
        for i, at in enumerate(g.index):
            later = v[i + 1:][t[i + 1:] - t[i] <= np.timedelta64(HOURS, "h")]
            if len(later):
                x.loc[at, "y"] = float(round(v[i] - later.min(), 2) >= DROP)
    return x[x.y.notna()].reset_index(drop=True)


ALL = ["血紅素", "和上次差", *OTHERS]
logistic = lambda: make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(max_iter=1000))
MODELS = {"只看血紅素": (["血紅素"], logistic), "邏輯迴歸": (ALL, logistic), "梯度提升樹": (ALL, lambda: HistGradientBoostingClassifier(max_iter=100, max_depth=3, learning_rate=0.05, random_state=0))}


def score(x, cols, make, by_patient=True, rounds=10, y=None):
    """每輪切 5 份輪流當考題，回傳每輪的（AUC, 平均精確率）。"""
    y, out = x.y.values if y is None else y, []
    for seed in range(rounds):
        split = (StratifiedGroupKFold if by_patient else StratifiedKFold)(5, shuffle=True, random_state=seed)
        p = np.zeros(len(x))
        for a, b in split.split(x, y, x.subject_id if by_patient else None):
            assert not by_patient or not set(x.subject_id[a]) & set(x.subject_id[b])
            p[b] = make().fit(x[cols].iloc[a], y[a]).predict_proba(x[cols].iloc[b])[:, 1]
        out.append((roc_auc_score(y, p), average_precision_score(y, p)))
    return np.array(out)


if __name__ == "__main__":
    x = table()
    print(f"{len(x)} 次，發生 {int(x.y.sum())} 次（{x.y.mean():.1%}），{x.subject_id.nunique()} 位病人，{x[x.y == 1].subject_id.nunique()} 位發生過")
    for name, (cols, make) in MODELS.items():
        for by_patient in (False, True):
            s = score(x, cols, make, by_patient)
            print(f"{name}｜{'照病人切' if by_patient else '隨機切'}：AUC {s[:, 0].mean():.2f}（{s[:, 0].min():.2f}～{s[:, 0].max():.2f}），平均精確率 {s[:, 1].mean():.2f}")
    mixed = np.random.default_rng(0).permutation(x.y.values)
    print(f"答案打亂重跑：AUC {score(x, ALL, MODELS['梯度提升樹'][1], y=mixed, rounds=5)[:, 0].mean():.2f}（應該接近 0.5）")
