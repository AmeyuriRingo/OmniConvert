"""Скачивает модель удаления фона в папку models: python scripts/fetch_model.py

Нужна для запуска из исходников и тестов. Пользователи собранной программы получают её вместе
с компонентом удаления фона (src/core/background.py). Адрес и SHA-256 берутся из того же списка.
"""
import hashlib
import json
import os
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "src" / "core" / "background.json"
MODELS = ROOT / "models"


class DownloadError(Exception):
    pass


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def model_entry():
    files = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]
    return next(f for f in files if f["kind"] == "model")


def download(entry=None, target=None):
    """Скачивает, если файла ещё нет или он испорчен. Неполный файл не остаётся."""
    entry = entry or model_entry()
    target = Path(target or MODELS / entry["name"])
    if target.exists() and sha256(target) == entry["sha256"]:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    try:
        with urllib.request.urlopen(entry["url"]) as response, open(partial, "wb") as f:
            while chunk := response.read(1024 * 1024):
                f.write(chunk)
        if sha256(partial) != entry["sha256"]:
            raise DownloadError(f"SHA-256 {entry['url']} не совпала: файл испорчен или подменён")
        os.replace(partial, target)
        return target
    finally:
        partial.unlink(missing_ok=True)


if __name__ == "__main__":
    print(download())
