"""Маленькие настоящие файлы для тестов и для самопроверки собранной программы.

Запуск напрямую: python tests/samples.py <папка>
"""
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
import openpyxl
import pymupdf
from docx import Document
from PIL import Image

IMAGES = ["png", "jpg", "jpeg", "webp", "bmp", "gif", "tiff", "tif"]
VIDEOS = ["mp4", "mkv", "avi", "mov", "webm"]
AUDIOS = ["mp3", "wav", "flac", "aac", "ogg"]
NAMES = ([f"image.{e}" for e in IMAGES] + [f"video.{e}" for e in VIDEOS] + [f"audio.{e}" for e in AUDIOS]
         + ["doc.pdf", "doc.docx", "doc.txt", "doc.md", "doc.html", "table.csv", "table.xlsx"])


def ffmpeg(*args):
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", *map(str, args)], check=True)


def make_video(path, size="160x120", seconds=1, source="testsrc"):
    ffmpeg("-f", "lavfi", "-i", f"{source}=s={size}:r=25", "-f", "lavfi", "-i", "sine",
           "-t", seconds, "-pix_fmt", "yuv420p", path)


def make_xlsx(path, sheets):
    book = openpyxl.Workbook()
    book.remove(book.active)
    for name, rows in sheets.items():
        sheet = book.create_sheet(name)
        for row in rows:
            sheet.append(row)
    book.save(path)


def create_all(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for ext in IMAGES:
        Image.new("RGB", (80, 60), (200, 30, 30)).save(folder / f"image.{ext}")
    for ext in VIDEOS:
        make_video(folder / f"video.{ext}")
    for ext in AUDIOS:
        ffmpeg("-f", "lavfi", "-i", "sine", "-t", 1, folder / f"audio.{ext}")

    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 72), "Hello")
    pdf.save(folder / "doc.pdf")
    pdf.close()
    word = Document()
    word.add_heading("Заголовок")
    word.add_paragraph("Привет, мир")
    word.save(folder / "doc.docx")
    (folder / "doc.txt").write_text("Привет, мир\n", encoding="utf-8")
    (folder / "doc.md").write_text("# Заголовок\n\nПривет, мир\n", encoding="utf-8")
    (folder / "doc.html").write_text(
        '<meta charset="utf-8"><h1>Заголовок</h1><p>Привет, мир</p>', encoding="utf-8")
    (folder / "table.csv").write_text("id,имя\n1,Анна\n", encoding="utf-8")
    make_xlsx(folder / "table.xlsx", {"Лист1": [["id", "имя"], [1, "Анна"]]})


if __name__ == "__main__":
    create_all(sys.argv[1])
