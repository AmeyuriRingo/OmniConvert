"""Версии всех библиотек закреплены: сборка на GitHub получает то же, на чём проходят тесты."""
from pathlib import Path

import background_manifest
from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[1]


def lines(name):
    return [line.strip() for line in (ROOT / name).read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")]


def test_every_installed_dependency_is_pinned():
    names = [Requirement(line).name for name in ("requirements.txt", "requirements-dev.txt")
             for line in lines(name) if not line.startswith("-")]
    pinned = dict(line.split("==") for line in lines("requirements-lock.txt"))
    assert {background_manifest.project(name): version for name, version in pinned.items()} \
        == background_manifest.closure(names)


def test_ordinary_install_uses_the_pinned_versions():
    assert "-c requirements-lock.txt" in lines("requirements.txt")
