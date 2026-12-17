"""Каждая пара форматов, которую предлагает окно, должна реально конвертироваться."""
from pathlib import Path

import pymupdf
import pytest
from docx import Document
from PIL import Image
import openpyxl

import samples

SOURCES = ([f"image.{e}" for e in samples.IMAGES] + [f"video.{e}" for e in samples.VIDEOS]
           + [f"audio.{e}" for e in samples.AUDIOS]
           + ["doc.pdf", "doc.docx", "doc.txt", "doc.md", "doc.html", "table.csv", "table.xlsx"])
PILLOW_NAME = {"JPG": "JPEG"}


def offered_formats(path):
    from ui.main_window import FileItemWidget

    widget = FileItemWidget(str(path))  # ссылка держит список форматов живым
    combo = widget.combo_format
    model = combo.model()
    return [combo.itemText(i) for i in range(combo.count())
            if combo.itemText(i) and model.item(i).isEnabled()]


def assert_readable(path, target):
    """Открывает результат независимой от конвертера библиотекой."""
    assert path.stat().st_size > 0
    if target in ("PNG", "JPG", "WEBP", "BMP", "GIF"):
        with Image.open(path) as image:
            assert image.format == PILLOW_NAME.get(target, target)
    elif target == "DOCX":
        assert Document(path).paragraphs
    elif target == "PDF":
        assert pymupdf.open(path).page_count == 1
    elif target == "XLSX":
        assert openpyxl.load_workbook(path).active["B2"].value == "Анна"
    elif target in ("TXT", "MD", "HTML", "CSV"):
        assert path.read_text(encoding="utf-8").strip()
    else:
        samples.ffmpeg("-i", path, "-f", "null", "-")


@pytest.mark.parametrize("name", SOURCES)
def test_every_offered_format_converts(app, sample_dir, convert, name):
    targets = offered_formats(sample_dir / name)
    assert targets
    failures = []
    for target in targets:
        ok, message, created = convert(sample_dir / name, target)
        if not ok:
            failures.append(f"{target}: {message}")
            continue
        assert [Path(n).suffix for n in created] == [f".{target.lower()}"]
        assert_readable(next(iter(created.values())), target)
    assert not failures, "\n".join(failures)
