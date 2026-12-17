"""Каждая пара форматов, которую предлагает окно, должна реально конвертироваться."""
from pathlib import Path

import pymupdf
import pytest
from docx import Document
from PIL import Image
import openpyxl

import samples

PILLOW_NAME = {"JPG": "JPEG"}


def offered_formats(path):
    from ui.file_row import FileRow

    return FileRow(str(path)).formats()


def test_every_catalog_format_has_a_sample():
    from core import catalog

    extensions = {ext for op in catalog.OPERATIONS for ext in op.sources} | set(catalog.SYNONYMS)
    assert {Path(name).suffix for name in samples.NAMES} == extensions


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


@pytest.mark.parametrize("name", samples.NAMES)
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
