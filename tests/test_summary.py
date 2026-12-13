"""核對 LLM 摘要：寫錯的都要抓到，寫對的不能誤擋。"""
import pytest

from summary import facts, fixed, problems, write

F = facts({"unit": "mEq/L", "previous": 6.3, "current": 6.9, "hours": 9.1})
GOOD = "這次 6.9，上次 6.3，上升 0.6（9.5%），高於危急上限 6.5，請立即通知。"


def test_a_correct_summary_passes():
    assert problems(GOOD, F) == []


@pytest.mark.parametrize("old, new", [
    ("這次 6.9", "這次 6.6"), ("這次 6.9，上次 6.3", "這次 6.3，上次 6.9"), ("這次 6.9", "這次 69"), ("上次 6.3，", ""),
    ("上升", "下降"), ("高於危急上限 6.5，", ""), ("請立即通知", "不提醒"), ("0.6", "0.9"), ("6.9", "六點九")])
def test_every_wrong_summary_is_caught(old, new):
    assert old in GOOD and problems(GOOD.replace(old, new), F)


def test_a_normal_result_must_not_be_called_critical():
    f = facts({"unit": "mEq/L", "previous": 4.2, "current": 4.3, "hours": 24})
    text = "這次 4.3，上次 4.2，上升 0.1，不提醒。"
    assert problems(text, f) == [] and problems(text + "已達危急值", f)


DATA = {"unit": "mEq/L", "previous": 6.3, "current": 6.9, "hours": 9.1}
SOP = {"SOP-04": "疑似抗凝血劑汙染\n鉀離子高得不合理時，檢體可能混到含鉀的 EDTA 抗凝血劑。"}


def replies(*texts):
    left = [t if isinstance(t, dict) else {"summary": t} for t in texts]
    asked = []
    return (lambda p: asked.append(p) or left.pop(0)), asked


def test_a_cause_without_a_source_is_caught():
    assert problems(GOOD + "可能是腎衰竭。", F)


def test_wrong_once_is_written_again_and_told_why():
    ask, asked = replies(GOOD.replace("這次 6.9", "這次 6.6"), GOOD)
    assert write(DATA, SOP, ask) == {"summary": GOOD, "by": "LLM"}
    assert "6.6" in asked[1]


def test_wrong_twice_falls_back_to_the_fixed_sentence():
    ask, asked = replies("這次 6.6", "")
    got = write(DATA, SOP, ask)
    assert got["by"] == "固定句子" and problems(got["summary"], F) == [] and len(asked) == 2


@pytest.mark.parametrize("value", [2.3, 4.1, 6.3, 25])
def test_the_fixed_sentence_is_always_right(value):
    f = facts({**DATA, "current": value})
    assert problems(fixed(f), f) == []


@pytest.mark.parametrize("source, quote, kept", [
    ("SOP-04", "檢體可能混到含鉀的 EDTA 抗凝血劑", True), ("SOP-99", "檢體可能混到含鉀的 EDTA 抗凝血劑", False),
    ("SOP-04", "病人可能是腎衰竭造成", False), ("SOP-04", "", False)])
def test_a_note_is_kept_only_with_a_real_source(source, quote, kept):
    ask, _ = replies({"summary": GOOD, "note": "檢體可能混到抗凝血劑。", "source": source, "quote": quote})
    assert ("note" in write(DATA, SOP, ask)) is kept
