"""Удаление фона: отдельно скачиваемый компонент.

Нейросеть и библиотеки для неё занимают около 300 МБ, и нужны они одной функции, поэтому в
установщик не входят. Компонент состоит из колёс (wheel) с PyPI и модели IS-Net с GitHub-релиза
rembg. Список файлов с адресами, размерами и SHA-256 лежит в background.json рядом с этим файлом,
его пишет scripts/background_manifest.py. Каждый файл проверяется до распаковки.

Компонент ставится в %LOCALAPPDATA%/OmniConvert/background/<ключ>, где ключ зависит от списка
файлов: новая версия программы с другими библиотеками не возьмёт старые.
"""
import hashlib
import json
import os
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

MANIFEST = Path(__file__).with_name("background.json")
CHUNK = 1024 * 1024
MARKER = "installed.json"


class DownloadError(Exception):
    pass


def megabytes(size):
    return f"{round(size / 1024 / 1024)} МБ"


def data_dir():
    base = os.environ.get("OMNICONVERT_DATA") or os.path.join(
        os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "OmniConvert")
    return Path(base) / "background"


class Component:
    def __init__(self, manifest, root):
        self.files = manifest["files"]
        self.root = Path(root)
        key = hashlib.sha256(json.dumps(self.files, sort_keys=True).encode()).hexdigest()[:12]
        self.folder = self.root / key
        self.lib = self.folder / "lib"

    @classmethod
    def load(cls, path, root):
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f), root)

    @property
    def size(self):
        """Сколько скачивать, в байтах."""
        return sum(f["size"] for f in self.files)

    def is_installed(self):
        return (self.folder / MARKER).is_file()

    def model_path(self):
        model = next(f for f in self.files if f["kind"] == "model")
        return self.folder / "models" / model["name"]

    def activate(self):
        """Библиотеки компонента становятся видны import. Встроенные в программу важнее."""
        if self.is_installed() and str(self.lib) not in sys.path:
            sys.path.append(str(self.lib))

    def install(self, on_progress=lambda percent: None, check=lambda: None):
        """Скачивает, проверяет и распаковывает. Прерванная или неудачная установка не оставляет файлов."""
        if self.is_installed():
            return
        staging = self.root / (self.folder.name + ".part")
        shutil.rmtree(staging, ignore_errors=True)
        downloads = staging / "downloads"
        downloads.mkdir(parents=True)
        try:
            done = 0
            for f in self.files:
                path = downloads / f["name"]
                done = self._download(f, path, done, on_progress, check)
                if f["kind"] == "wheel":
                    unpack(path, staging / "lib")
                else:
                    (staging / "models").mkdir(exist_ok=True)
                    os.replace(path, staging / "models" / f["name"])
                path.unlink(missing_ok=True)
            downloads.rmdir()
            (staging / MARKER).write_text(json.dumps({"files": self.files}), encoding="utf-8")
            check()
            for old in self.root.iterdir():  # прошлые версии компонента больше не нужны
                if old != staging:
                    shutil.rmtree(old, ignore_errors=True)
            os.replace(staging, self.folder)
            on_progress(100)
        finally:
            shutil.rmtree(staging, ignore_errors=True)

    def _download(self, f, path, done, on_progress, check):
        digest = hashlib.sha256()
        received = 0
        with urllib.request.urlopen(f["url"], timeout=60) as response, open(path, "wb") as out:
            while chunk := response.read(CHUNK):
                check()
                out.write(chunk)
                digest.update(chunk)
                received += len(chunk)
                on_progress(min(99, (done + received) * 100 // self.size))
        if received != f["size"] or digest.hexdigest() != f["sha256"]:
            raise DownloadError(f"{f['name']}: размер или SHA-256 не совпали, файл испорчен или подменён")
        return done + received


def unpack(archive, target):
    target = target.resolve()
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            path = (target / name).resolve()
            if not path.is_relative_to(target):
                raise DownloadError(f"{archive.name}: файл {name} выходит за пределы папки")
        z.extractall(target)


_component = None


def component():
    """Компонент, который знает эта версия программы."""
    global _component
    if _component is None:
        manifest = os.environ.get("OMNICONVERT_BACKGROUND_MANIFEST") or MANIFEST
        _component = Component.load(manifest, data_dir())
    return _component


def install_from_command_line():
    """OmniConvert.exe --install-background: код 0, если компонент установлен и проверен."""
    target = component()
    print(f"Удаление фона: {len(target.files)} файлов, {megabytes(target.size)}, в {target.folder}")
    try:
        target.install()
    except Exception as e:  # noqa: BLE001 — сообщение уходит в лог, код выхода говорит об ошибке
        print(f"Не удалось установить удаление фона: {e}", file=sys.stderr)
        return 1
    print("Удаление фона установлено")
    return 0
