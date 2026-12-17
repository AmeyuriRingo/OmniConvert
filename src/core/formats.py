"""Какие файлы программа принимает и во что их умеет превращать.

Единственное место со списками форматов: окно и конвертер берут их отсюда.
"""
import os

EXTENSIONS = {
    "image": {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tiff"},
    "video": {".mp4", ".mkv", ".avi", ".mov", ".webm"},
    "audio": {".mp3", ".wav", ".flac", ".aac", ".ogg"},
    "doc": {".pdf", ".docx", ".txt", ".md", ".html"},
    "table": {".csv", ".xlsx"},
}

# Форматы, которые можно применить сразу ко всем файлам категории
CATEGORY_TARGETS = {
    "image": ["PNG", "JPG", "WEBP", "BMP", "GIF"],
    "video": ["MP4", "MKV", "AVI", "MOV", "WEBM", "GIF"],
    "audio": ["MP3", "WAV", "FLAC", "AAC", "OGG"],
    "doc": ["DOCX", "TXT", "MD", "HTML", "PDF"],
    "table": ["CSV", "XLSX"],
}
TRANSPARENT_TARGETS = ["PNG", "WEBP", "GIF"]

_DEFAULT_TARGET = {"image": "JPG", "video": "MP4", "audio": "MP3", "doc": "DOCX"}


def extension(path):
    return os.path.splitext(path)[1].lower()


def category(path):
    """Категория файла или None, если формат не поддерживается."""
    ext = extension(path)
    return next((name for name, exts in EXTENSIONS.items() if ext in exts), None)


def target_groups(path):
    """Доступные форматы для файла: [(заголовок группы, [форматы])]."""
    kind, ext = category(path), extension(path)
    if kind == "image":
        return [("Изображения", CATEGORY_TARGETS["image"])]
    if kind == "video":
        return [("Видео", CATEGORY_TARGETS["video"]), ("Аудио", ["MP3", "WAV", "OGG"])]
    if kind == "audio":
        return [("Аудио", CATEGORY_TARGETS["audio"])]
    if kind == "doc":
        return [("Документы", ["DOCX", "PDF"] if ext == ".pdf" else ["DOCX", "TXT", "MD", "HTML"])]
    if kind == "table":
        return [("Таблицы", ["XLSX"] if ext == ".csv" else ["CSV"])]
    return []


def targets(path):
    return [target for _, group in target_groups(path) for target in group]


def default_target(path):
    """Формат, выбранный при добавлении файла."""
    available, own = targets(path), extension(path)[1:].upper()
    if own in available and own != "PDF":
        return own
    preferred = _DEFAULT_TARGET.get(category(path))
    return preferred if preferred in available else available[0]
