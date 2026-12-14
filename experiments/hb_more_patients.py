"""資料夠不夠：每輪留 20 位病人當考題，用 20、40、60、80 位病人學，看分數有沒有上升。"""
import numpy as np
from sklearn.metrics import roc_auc_score

from experiments.hb_risk import MODELS, table

x = table()
people = x.subject_id.unique()
got = {(name, n): [] for name in MODELS for n in (20, 40, 60, 80)}
for seed in range(60):
    order = np.random.default_rng(seed).permutation(people)
    test = x[x.subject_id.isin(order[:20])]
    if test.y.nunique() < 2:
        continue
    for name, n in got:
        cols, make = MODELS[name]
        learn = x[x.subject_id.isin(order[20:20 + n])]
        got[name, n].append(roc_auc_score(test.y, make().fit(learn[cols], learn.y).predict_proba(test[cols])[:, 1]))
for name in MODELS:
    print(name, "｜".join(f"{n} 位 {np.mean(got[name, n]):.3f}" for n in (20, 40, 60, 80)))
gap = np.array(got["梯度提升樹", 80]) - np.array(got["只看血紅素", 80])
print(f"80 位時，梯度提升樹減只看血紅素：平均 {gap.mean():+.3f}，{len(gap)} 輪中贏 {(gap > 0).sum()} 輪，中間 95% 的輪次 {np.percentile(gap, 2.5):+.2f}～{np.percentile(gap, 97.5):+.2f}")
