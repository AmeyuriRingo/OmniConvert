"""Тексты лицензий для сборки: всё, что программа везёт с собой, едет вместе со своей лицензией.

Лицензии библиотек берутся из установленного окружения, поэтому новая зависимость попадёт сюда
сама. FFmpeg, Pandoc и Qt своих полных текстов не везут, их тексты лежат в папке licenses.
"""
import importlib.metadata as metadata
import re
import sys
from pathlib import Path

import background_manifest

ROOT = Path(__file__).resolve().parents[1]
LICENSE_NAME = re.compile(r"licen[cs]e|copying|notice", re.IGNORECASE)


def bundled():
    """Библиотеки внутри программы, без отдельно скачиваемого удаления фона."""
    return sorted(background_manifest.closure(background_manifest.main_requirements()))


def package_files(name):
    """[(файл, путь внутри папки библиотеки)]"""
    dist = metadata.distribution(name)
    found = []
    for file in dist.files or []:
        folder, *rest = file.parts
        if folder.endswith(".dist-info") and rest and LICENSE_NAME.search(rest[-1]) and "Commercial" not in rest[-1]:
            found.append((Path(dist.locate_file(file)), Path(*(rest[1:] if rest[0] == "licenses" else rest))))
    return found


def build_datas():
    """[(файл, папка в сборке)] для OmniConvert.spec."""
    datas = [(str(ROOT / "LICENSE"), "."), (str(ROOT / "THIRD-PARTY-NOTICES.md"), "."),
             (str(Path(sys.base_prefix) / "LICENSE.txt"), "licenses/python")]
    datas += [(str(path), "licenses") for path in sorted((ROOT / "licenses").glob("*.txt"))]
    for name in bundled():
        datas += [(str(path), (Path("licenses") / name / inner.parent).as_posix())
                  for path, inner in package_files(name)]
    return datas
