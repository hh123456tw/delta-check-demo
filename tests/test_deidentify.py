"""去識別化：個資不能留下來，同一個人還是要認得出來。病人資料全部是編的。"""
import pytest

from deidentify import age, clean, code

KEY, OTHER = b"k" * 32, b"x" * 32
ROW = {"name": "測試病人甲", "national_id": "假身分證", "record_no": "1234567", "birthday": "1960-05-20", "sex": "F", "time": "2026-12-01 08:00:00", "item": "K", "value": 4.1, "unit": "mEq/L", "phone": "假電話"}


def test_nothing_that_names_the_patient_is_left():
    kept = str(clean(ROW, KEY))
    assert not [k for k in ("name", "national_id", "record_no", "birthday", "phone") if ROW[k] in kept]
    assert clean(ROW, KEY)["value"] == 4.1


def test_same_patient_same_code_and_others_differ():
    assert code("1234567", KEY) == code(" 1234567 ", KEY)
    assert code("1234567", KEY) != code("1234568", KEY)
    assert code("0123", KEY) != code("123", KEY)  # 開頭的 0 有意義
    assert code("1234567", KEY) != code("1234567", OTHER)


def test_age_counts_birthdays():
    assert age("1960-05-20", "2026-05-19 23:00:00") == 65
    assert age("1960-05-20", "2026-05-20 00:00:00") == 66


@pytest.mark.parametrize("change", [{"record_no": " "}, {"birthday": ""}, {"birthday": "2030-01-01"}])
def test_unusable_rows_are_refused(change):
    with pytest.raises(ValueError):
        clean({**ROW, **change}, KEY)


def test_short_key_is_refused():
    with pytest.raises(ValueError):
        code("1234567", b"short")
