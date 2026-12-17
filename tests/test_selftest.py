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


def test_missing_external_program_is_a_failure(tmp_path, monkeypatch):
    monkeypatch.setenv("PYPANDOC_PANDOC", "no-such-pandoc.exe")
    (tmp_path / "a.md").write_text("текст", encoding="utf-8")
    (tmp_path / "b.csv").write_text("a\n1\n", encoding="utf-8")
    code, report = self_test(tmp_path)
    assert code == 1
    assert "Pandoc" in report["a.md -> DOCX"]
    assert report["b.csv -> XLSX"] == "OK"


def test_background_removal_is_checked_on_one_image(tmp_path, monkeypatch):
    """Удаление фона медленное, поэтому проверяется на одном изображении."""
    from PIL import Image

    folder = tmp_path / "files"
    folder.mkdir()
    for name in ("a.png", "b.jpg"):
        Image.new("RGB", (4, 4)).save(folder / name)
    code, report = self_test(folder)
    assert code == 0
    assert [pair for pair in report if "фона" in pair] == ["a.png -> PNG (удаление фона)"]

    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / "rembg.py").write_text("raise ImportError('нет метаданных')", encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(broken))
    code, report = self_test(folder)
    assert code == 1
    assert "нет метаданных" in report["a.png -> PNG (удаление фона)"]


def test_missing_model_is_a_failure(tmp_path):
    """Без модели окно прячет удаление фона, а самопроверка обязана заметить пропажу."""
    import shutil

    from PIL import Image

    src = tmp_path / "src"
    shutil.copytree(MAIN.parent, src)  # папки models рядом с этой копией нет
    folder = tmp_path / "files"
    folder.mkdir()
    Image.new("RGB", (4, 4)).save(folder / "a.png")
    subprocess.run([sys.executable, str(src / "main.py"), "--self-test", str(folder)], capture_output=True)
    report = json.loads((folder / "self-test" / "report.json").read_text(encoding="utf-8"))
    assert "модель удаления фона" in report["a.png -> PNG (удаление фона)"]
