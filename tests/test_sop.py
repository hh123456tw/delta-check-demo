"""SOP 問答：有出處才回答，查不到就說查不到。"""
import pytest

from sop import NONE, answer, load, search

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
