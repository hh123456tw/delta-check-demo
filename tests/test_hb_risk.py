"""風險預測的資料表：答案要算對，而且不能偷看未來。數值是編的。"""
import pandas as pd

from experiments.hb_risk import HB, OTHERS, table


def make(tmp_path, rows):
    path = tmp_path / "lab.csv"
    pd.DataFrame([(i, *r) for i, r in enumerate(rows)], columns=["labevent_id", "subject_id", "itemid", "charttime", "valuenum"]).to_csv(path, index=False)
    return table(path)


def test_answer_uses_only_the_same_patient_within_72_hours(tmp_path):
    x = make(tmp_path, [
        (1, HB, "2100-01-01 00:00:00", 12.1), (1, HB, "2100-01-03 00:00:00", 10.1),  # 剛好掉 2.0
        (2, HB, "2100-01-01 00:00:00", 12.0), (2, HB, "2100-01-03 00:00:00", 10.1),  # 只掉 1.9
        (3, HB, "2100-01-01 00:00:00", 12.0), (3, HB, "2100-01-04 01:00:00", 8.0),   # 超過 72 小時，不知道答案
        (4, HB, "2100-01-01 00:00:00", 12.0)])                                       # 沒再驗，不知道答案
    assert dict(zip(x.subject_id, x.y)) == {1: 1.0, 2: 0.0}


def test_features_never_come_from_the_future_or_another_patient(tmp_path):
    inr = OTHERS["INR"]
    x = make(tmp_path, [
        (1, HB, "2100-01-02 00:00:00", 12.0), (1, HB, "2100-01-03 00:00:00", 11.0),
        (1, inr, "2100-01-01 00:00:00", 1.1), (1, inr, "2100-01-02 01:00:00", 9.9), (2, inr, "2100-01-02 00:00:00", 5.5)])
    assert x["INR"].tolist() == [1.1] and x["和上次差"].isna().all()
