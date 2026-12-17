"""Каталог операций: что программа умеет.

Новый формат добавляется здесь, в OPERATIONS (для документов в таблицы PANDOC_READER и
PANDOC_WRITER, они подставляются сюда). Окно, конвертер и самопроверка берут всё отсюда.
Идея каталога взята из Sweetch (Operations/Catalog.cs).
"""
import os
from dataclasses import dataclass
from typing import Callable

from core.documents import PANDOC_READER, PANDOC_WRITER, compress_pdf, convert_document, pdf_to_docx
from core.images import COMPRESSION, convert_image, remove_background
from core.job import Job
from core.media import convert_media
from core.tables import csv_to_xlsx, xlsx_to_csv
from core.tools import BACKGROUND_MODEL, FFMPEG, PANDOC, Tool

SYNONYMS = {".jpeg": ".jpg", ".tif": ".tiff"}


@dataclass(frozen=True)
class Category:
    title: str
    default_target: str  # формат при добавлении файла, если свой собственный недоступен


CATEGORIES = {
    "image": Category("🖼️ Изображения", "JPG"),
    "video": Category("🎬 Видео", "MP4"),
    "audio": Category("🎵 Аудио", "MP3"),
    "doc": Category("📄 Документы", "DOCX"),
    "table": Category("📊 Таблицы", "XLSX"),
}


@dataclass(frozen=True)
class Operation:
    category: str
    title: str                     # заголовок группы в списке форматов
    sources: frozenset             # расширения исходных файлов, без синонимов
    targets: tuple                 # форматы результата
    run: Callable[[Job], None]
    tool: Tool | None = None       # внешняя программа, без которой операция недоступна
    heavy: bool = False            # занимает весь компьютер, одновременно идут не больше двух
    compressible: frozenset = frozenset()  # форматы, на которые действует «Сжать файлы»
    remove_bg: bool = False        # заменяет обычную конвертацию при галочке «Удалить фон»


IMAGES = frozenset({".png", ".jpg", ".webp", ".bmp", ".gif", ".tiff"})
VIDEOS = frozenset({".mp4", ".mkv", ".avi", ".mov", ".webm"})

OPERATIONS = [
    Operation("image", "Изображения", IMAGES, ("PNG", "JPG", "WEBP", "BMP", "GIF"), convert_image,
              compressible=frozenset(COMPRESSION)),
    Operation("image", "Изображения", IMAGES, ("PNG", "WEBP", "GIF"), remove_background,
              tool=BACKGROUND_MODEL, heavy=True, compressible=frozenset(COMPRESSION), remove_bg=True),
    Operation("video", "Видео", VIDEOS, ("MP4", "MKV", "AVI", "MOV", "WEBM", "GIF"), convert_media,
              tool=FFMPEG, heavy=True),
    Operation("video", "Аудио", VIDEOS, ("MP3", "WAV", "OGG"), convert_media, tool=FFMPEG, heavy=True),
    Operation("audio", "Аудио", frozenset({".mp3", ".wav", ".flac", ".aac", ".ogg"}),
              ("MP3", "WAV", "FLAC", "AAC", "OGG"), convert_media, tool=FFMPEG),
    Operation("doc", "Документы", frozenset({".pdf"}), ("DOCX",), pdf_to_docx),
    Operation("doc", "Документы", frozenset({".pdf"}), ("PDF",), compress_pdf),
    Operation("doc", "Документы", frozenset(PANDOC_READER), tuple(PANDOC_WRITER), convert_document, tool=PANDOC),
    Operation("table", "Таблицы", frozenset({".csv"}), ("XLSX",), csv_to_xlsx),
    Operation("table", "Таблицы", frozenset({".xlsx"}), ("CSV",), xlsx_to_csv),
]


def extension(path):
    """Расширение в основном написании: .jpg и для .JPG, и для .jpeg."""
    ext = os.path.splitext(path)[1].lower()
    return SYNONYMS.get(ext, ext)


def category(path):
    """Категория файла или None, если формат не поддерживается."""
    ext = extension(path)
    return next((op.category for op in OPERATIONS if ext in op.sources), None)


def is_available(op):
    return op.tool is None or op.tool.is_available()


def offers_remove_bg(path):
    """Удаление фона подходит этому файлу, даже если сейчас не установлено."""
    ext = extension(path)
    return any(op.remove_bg and ext in op.sources for op in OPERATIONS)


def can_remove_bg(path):
    ext = extension(path)
    return any(op.remove_bg and ext in op.sources and is_available(op) for op in OPERATIONS)


def operations(path, remove_bg=False):
    """Операции для файла, в том числе те, чьей внешней программы сейчас нет.
    Удаление фона заменяет обычную конвертацию, только если оно доступно."""
    ext = extension(path)
    remove_bg = remove_bg and can_remove_bg(path)
    return [op for op in OPERATIONS if ext in op.sources and op.remove_bg == remove_bg]


def find(path, target, remove_bg=False):
    return next((op for op in operations(path, remove_bg) if target.upper() in op.targets), None)


def target_groups(path, remove_bg=False):
    """Доступные форматы для файла: {заголовок группы: [форматы]}."""
    groups = {}
    for op in operations(path, remove_bg):
        if is_available(op):
            groups.setdefault(op.title, []).extend(op.targets)
    return groups


def targets(path, remove_bg=False):
    return [target for group in target_groups(path, remove_bg).values() for target in group]


def default_target(path, remove_bg=False):
    """Формат, выбранный при добавлении файла."""
    available, own = targets(path, remove_bg), extension(path)[1:].upper()
    if own in available and own != "PDF":
        return own
    preferred = CATEGORIES[category(path)].default_target
    return preferred if preferred in available else available[0]


def refusal(path):
    """Почему с файлом ничего нельзя сделать, или None, если можно."""
    if targets(path):
        return None
    missing = [op.tool.title for op in operations(path)]
    if missing:
        return f"не найдена {missing[0]}"
    return f"формат {extension(path) or 'без расширения'} не поддерживается"


def can_compress(path, target, remove_bg=False):
    op = find(path, target, remove_bg)
    return op is not None and target.upper() in op.compressible


def can_merge(paths):
    """Склеить можно только PDF, и только если их хотя бы два."""
    return len(paths) >= 2 and all(extension(path) == ".pdf" for path in paths)
