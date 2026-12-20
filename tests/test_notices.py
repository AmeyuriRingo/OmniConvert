"""Уведомления об авторских правах на перенесённый код лежат в репозитории и попадают в сборку."""
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_borrowed_code_names_its_author_and_license():
    notices = (ROOT / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8")
    assert "Copyright (c) 2026 DragShift contributors" in notices
    assert "Permission is hereby granted, free of charge" in notices
    borrowed = [p.relative_to(ROOT).as_posix() for p in (ROOT / "src").rglob("*.py")
                if "Copyright (c) 2026" in " ".join(p.read_text(encoding="utf-8").split())]
    assert sorted(borrowed) == ["src/core/drag.py", "src/core/wheel.py", "src/ui/wheel.py"]
    assert all(path in notices for path in borrowed)


def test_notices_are_part_of_the_build():
    assert "'THIRD-PARTY-NOTICES.md'" in (ROOT / "OmniConvert.spec").read_text(encoding="utf-8")
