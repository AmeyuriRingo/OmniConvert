import pytest
from docx import Document


def test_txt_lines_and_symbols_are_kept_literally(tmp_path, convert):
    (tmp_path / "a.txt").write_text("# не заголовок\nвторая *строка*\n\nабзац <b>\n", encoding="utf-8")
    ok, message, created = convert(tmp_path / "a.txt", "DOCX")
    assert ok, message
    paragraphs = Document(next(iter(created.values()))).paragraphs
    assert [p.text for p in paragraphs] == ["# не заголовок\nвторая *строка*", "абзац <b>"]
    assert not any(p.style.name.startswith("Heading") for p in paragraphs)


def test_txt_in_windows_1251_is_readable(tmp_path, convert):
    (tmp_path / "a.txt").write_text("Привет", encoding="cp1251")
    ok, message, created = convert(tmp_path / "a.txt", "MD")
    assert ok, message
    assert created["a_converted.md"].read_text(encoding="utf-8").strip() == "Привет"


def test_html_declares_its_encoding(sample_dir, convert):
    """Без указания кодировки браузер показывает русский текст кракозябрами."""
    _, _, created = convert(sample_dir / "doc.md", "HTML")
    assert 'charset="utf-8"' in next(iter(created.values())).read_text(encoding="utf-8").lower()


@pytest.mark.parametrize("name", ["отчёт [1].md", "a & b's 100%.md"])
def test_unusual_file_names(tmp_path, convert, name):
    (tmp_path / name).write_text("текст", encoding="utf-8")
    ok, message, created = convert(tmp_path / name, "DOCX")
    assert ok, message
    assert Document(next(iter(created.values()))).paragraphs[0].text == "текст"
