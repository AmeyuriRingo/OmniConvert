"""Уведомления об авторских правах на перенесённый код лежат в репозитории и попадают в сборку."""
import re
from pathlib import Path

import licenses

ROOT = Path(__file__).parents[1]


def test_borrowed_code_names_its_author_and_license():
    notices = (ROOT / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8")
    assert "Copyright (c) 2026 DragShift contributors" in notices
    assert "Permission is hereby granted, free of charge" in notices
    borrowed = [p.relative_to(ROOT).as_posix() for p in (ROOT / "src").rglob("*.py")
                if "Copyright (c) 2026" in " ".join(p.read_text(encoding="utf-8").split())]
    assert sorted(borrowed) == ["src/core/drag.py", "src/core/wheel.py", "src/ui/wheel.py"]
    assert all(path in notices for path in borrowed)


# Полный текст лицензии лежит в репозитории: в самих пакетах его нет
TEXT_IN_REPOSITORY = {"pymupdf": "LICENSE", "pypandoc-binary": "licenses/GPL-2.0.txt",
                      **dict.fromkeys(("pyside6", "pyside6-addons", "pyside6-essentials", "shiboken6"),
                                      "licenses/LGPL-3.0.txt")}


def test_notices_are_part_of_the_build():
    assert "licenses.build_datas()" in (ROOT / "OmniConvert.spec").read_text(encoding="utf-8")
    datas = licenses.build_datas()
    assert all(Path(source).is_file() for source, _ in datas)
    names = {f"{folder}/{Path(source).name}" for source, folder in datas}
    assert {"./LICENSE", "./THIRD-PARTY-NOTICES.md", "licenses/GPL-2.0.txt", "licenses/GPL-3.0.txt",
            "licenses/LGPL-3.0.txt", "licenses/python/LICENSE.txt"} <= names


def test_every_bundled_library_ships_its_license():
    without = [name for name in licenses.bundled()
               if not licenses.package_files(name) and name not in TEXT_IN_REPOSITORY]
    assert not without
    assert all((ROOT / path).is_file() for path in TEXT_IN_REPOSITORY.values())


def test_notices_name_the_bundled_versions():
    notices = (ROOT / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8")
    pinned = dict(re.findall(r"^([\w-]+)==(\S+)$", (ROOT / "requirements-lock.txt").read_text(encoding="utf-8"), re.M))
    assert f"PyMuPDF {pinned['pymupdf']} " in notices
    assert f"PySide6 {pinned['pyside6']} " in notices
