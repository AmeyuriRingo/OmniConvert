"""Самопроверка: этой же командой проверяется собранный OmniConvert.exe."""
import json
import subprocess
import sys
from pathlib import Path

MAIN = Path(__file__).parents[1] / "src" / "main.py"


def self_test(folder):
    code = subprocess.run([sys.executable, str(MAIN), "--self-test", str(folder)], capture_output=True).returncode
    return code, json.loads((folder / "self-test" / "report.json").read_text(encoding="utf-8"))


def test_reports_success_for_every_pair(tmp_path):
    (tmp_path / "a.md").write_text("текст", encoding="utf-8")
    code, report = self_test(tmp_path)
    assert code == 0
    assert report == {f"a.md -> {target}": "OK" for target in ("DOCX", "TXT", "MD", "HTML")}


def test_fails_when_a_pair_is_broken(tmp_path):
    (tmp_path / "a.csv").write_text("a\n1\n", encoding="utf-8")
    (tmp_path / "b.xlsx").write_bytes(b"broken")
    code, report = self_test(tmp_path)
    assert code == 1
    assert report["a.csv -> XLSX"] == "OK"
    assert "повреждён" in report["b.xlsx -> CSV"]


def test_empty_folder_is_not_a_success(tmp_path):
    code, report = self_test(tmp_path)
    assert (code, report) == (1, {})
