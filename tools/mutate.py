"""故意把程式改壞，確認測試擋得住。每次都改在暫存的副本，不動原檔。"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BREAKS = {
    "拿掉「照病人分開」": ("delta.py", "PARTITION BY patient ORDER BY", "ORDER BY"),
    "把空的數值當成 0": ("rules.py", 'raise BadInput(f"{name} 沒有數值，不能當成 0")', "return 0"),
    "不檢查單位": ("rules.py", 'if data.get("unit") not in UNITS:', "if False:"),
    "拿掉危急值檢查": ("rules.py", "return value < LOW or value > HIGH", "return False"),
    "不懷疑超過 20 的檢體": ("rules.py", "now > ODD", "False"),
    "續抓時不去重": ("pipeline.py", "and r != have[r[0]]", ""),
    "不核對 LLM 的出處": ("sop.py", "quote in sop[source]", "True"),
    "病歷號直接存": ("pipeline.py", 'code(r["subject_id"], key)', 'r["subject_id"]'),
}


def run_tests(change=None):
    """回傳（通過幾個, 失敗幾個）。"""
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "experiments").mkdir()
        for name in ("delta.py", "rules.py", "pipeline.py", "deidentify.py", "experiments/hb_risk.py", "sop.py", "monitor.py", "daily.py", "llm.py"):
            shutil.copy(name, Path(tmp, name))
        shutil.copytree("tests", Path(tmp, "tests"), ignore=shutil.ignore_patterns("__pycache__"))
        Path(tmp, "data").mkdir()
        shutil.copy("data/sop.md", Path(tmp, "data"))
        if change:
            name, old, new = change
            path = Path(tmp, name)
            text = path.read_text(encoding="utf-8")
            assert text.count(old) == 1, old
            path.write_text(text.replace(old, new), encoding="utf-8")
        out = subprocess.run([sys.executable, "-X", "utf8", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"], cwd=tmp,
                             capture_output=True, text=True, encoding="utf-8").stdout
    count = lambda word: int((re.search(rf"(\d+) {word}", out) or [0, 0])[1])
    assert count("passed") + count("failed"), out
    return count("passed"), count("failed")


def report():
    passed, failed = run_tests()
    assert passed and not failed
    broken = {name: run_tests(change)[1] for name, change in BREAKS.items()}
    assert all(broken.values()), broken
    return passed, broken


if __name__ == "__main__":
    print(report())
