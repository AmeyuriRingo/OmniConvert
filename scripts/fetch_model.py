"""Скачивает модель удаления фона для сборки: python scripts/fetch_model.py

OmniConvert.spec вызывает его сам. Модель не хранится в git: 170 МБ больше лимита GitHub.
"""
import hashlib
import os
import sys
import urllib.request
from pathlib import Path

# Модель IS-Net (DIS), лицензия Apache-2.0. Адрес и контрольная сумма те же, что в rembg
NAME = "isnet-general-use.onnx"
URL = f"https://github.com/danielgatis/rembg/releases/download/v0.0.0/{NAME}"
MD5 = "fc16ebd8b0c10d971d3513d564d01e29"
TARGET = Path(__file__).resolve().parents[1] / "models" / NAME


class DownloadError(Exception):
    pass


def md5(path):
    digest = hashlib.md5()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def download(url=URL, checksum=MD5, target=TARGET):
    """Скачивает, если файла ещё нет или он испорчен. Неполный файл не остаётся."""
    target = Path(target)
    if target.exists() and md5(target) == checksum:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    try:
        with urllib.request.urlopen(url) as response, open(partial, "wb") as f:
            while chunk := response.read(1024 * 1024):
                f.write(chunk)
        if md5(partial) != checksum:
            raise DownloadError(f"Контрольная сумма {url} не совпала: файл испорчен или подменён")
        os.replace(partial, target)
        return target
    finally:
        partial.unlink(missing_ok=True)


if __name__ == "__main__":
    print(download(*sys.argv[1:]))
