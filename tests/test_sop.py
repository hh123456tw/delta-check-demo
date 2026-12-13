"""SOP 問答：有出處才回答，查不到就說查不到。"""
import pytest

from sop import NONE, answer, load, pick, search

SOP = load("data/sop.md")
GOOD = {"found": True, "answer": "15 分鐘內用電話通知。", "source": "SOP-02", "quote": "15 分鐘內用電話通知臨床單位"}
ASK = "危急值要多久內通知？"


def test_all_sections_are_read():
    assert list(SOP) == [f"SOP-0{i}" for i in range(1, 8)]


@pytest.mark.parametrize("question, source", [
    (ASK, "SOP-02"), ("溶血的檢體怎麼辦", "SOP-05"), ("報告發出去才發現要更正", "SOP-06"), ("血清檢體要保存幾天", "SOP-07")])
def test_the_right_section_is_found(question, source):
    assert source in search(question, SOP)


def test_a_grounded_answer_is_shown_with_its_source():
    assert answer(ASK, SOP, lambda p: GOOD)["source"] == "SOP-02"


def test_naming_its_own_section_is_fine_but_another_number_is_not():
    assert answer(ASK, SOP, lambda p: {**GOOD, "answer": "依 SOP-02，15 分鐘內通知。"})["source"] == "SOP-02"
    assert answer(ASK, SOP, lambda p: {**GOOD, "answer": "依 SOP-03，15 分鐘內通知。"})["source"] is None


@pytest.mark.parametrize("change", [
    {"quote": "30 分鐘內用電話通知"}, {"answer": "30 分鐘內通知。"}, {"source": "SOP-99"}, {"source": None}, {"quote": ""}, {"found": False}])
def test_anything_without_support_becomes_not_found(change):
    assert answer(ASK, SOP, lambda p: {**GOOD, **change}) == {"answer": NONE, "source": None}


def test_an_unrelated_question_never_reaches_the_llm():
    assert answer("xyz", SOP, lambda p: pytest.fail("不該呼叫"))["source"] is None


@pytest.mark.parametrize("reply", [None, "文字", [GOOD], {**GOOD, "source": ["SOP-02"]}])
def test_a_reply_in_the_wrong_shape_is_not_found_instead_of_a_crash(reply):
    assert answer(ASK, SOP, lambda p: reply)["source"] is None


HIGH = {"unit": "mEq/L", "previous": 4.2, "current": 7.5, "hours": 12}


@pytest.mark.parametrize("reply, source", [
    ({"source": "SOP-02"}, "SOP-02"), ({"source": "SOP-02", "note": "不屬於危急值，不必通知"}, "SOP-02"),
    ({"source": "SOP-99"}, None), ({"source": ""}, None), ({"source": ["SOP-02"]}, None), ({}, None), ([], None), (None, None), ("SOP-02", None)])
def test_only_a_real_section_number_is_taken_from_the_ai(reply, source):
    assert pick(HIGH, SOP, lambda p: reply) == source


@pytest.mark.parametrize("now", [4.3, 5.1])  # 變化正常、變化偏大
def test_no_sop_is_picked_when_none_fits(now):
    assert pick({**HIGH, "current": now}, SOP, lambda p: pytest.fail("不該呼叫")) is None


def test_a_critical_result_without_a_previous_one_still_gets_a_sop():
    assert pick({"unit": "mEq/L", "previous": None, "current": 7.5}, SOP, lambda p: {"source": "SOP-02"}) == "SOP-02"


@pytest.mark.parametrize("said", ["", "好的：SOP-02", None])
def test_a_reply_that_is_not_json_means_nothing_was_found(said, monkeypatch):
    import io
    import json

    import llm
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test")
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(json.dumps({"choices": [{"message": {"content": said}}]}).encode()))
    assert pick(HIGH, SOP, llm.ask) is None and answer(ASK, SOP, llm.ask)["source"] is None
