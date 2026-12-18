"""Пишет src/core/background.json, список файлов компонента удаления фона:
python scripts/background_manifest.py

Запускать после изменения версий в requirements.txt. Библиотеки компонента: всё, что нужно
rembg и onnxruntime, кроме того, что и так есть в основной программе. Версии берутся из
установленного окружения, адреса и SHA-256 колёс из PyPI.
"""
import hashlib
import importlib.metadata as metadata
import json
import re
import sys
import urllib.request
from pathlib import Path

from packaging import tags
from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "src" / "core" / "background.json"
COMPONENT = ("rembg", "onnxruntime")
BUILD_ONLY = ("pyinstaller",)

# Модель IS-Net (DIS), лицензия Apache-2.0. Адрес тот же, что в rembg; MD5 из rembg проверяет
# скачанный файл, прежде чем записать его SHA-256 в список
MODEL_NAME = "isnet-general-use.onnx"
MODEL_URL = f"https://github.com/danielgatis/rembg/releases/download/v0.0.0/{MODEL_NAME}"
MODEL_MD5 = "fc16ebd8b0c10d971d3513d564d01e29"


def project(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def closure(names):
    """Установленные пакеты вместе с зависимостями: {проект: версия}."""
    found, stack = {}, list(names)
    while stack:
        dist = metadata.distribution(stack.pop())
        key = project(dist.metadata["Name"])
        if key in found:
            continue
        found[key] = dist.version
        for line in dist.requires or []:
            requirement = Requirement(line)
            if not requirement.marker or requirement.marker.evaluate({"extra": ""}):
                stack.append(requirement.name)
    return found


def main_requirements():
    names = [Requirement(line).name for line in (ROOT / "requirements.txt").read_text().splitlines()
             if line.strip() and not line.startswith(("#", "-"))]
    return [name for name in names if project(name) not in COMPONENT + BUILD_ONLY]


def component_dists():
    main = closure(main_requirements())
    return {name: version for name, version in closure(COMPONENT).items() if name not in main}


def component_modules():
    """Имена для import, под которыми библиотеки компонента видны программе."""
    owners = metadata.packages_distributions()
    dists = component_dists()
    return {module for module, projects in owners.items() if all(project(p) in dists for p in projects)}


def best_wheel(files):
    """Колесо для этой версии Python под 64-битную Windows."""
    python = sys.version_info[:2]
    supported = [str(t) for t in tags.cpython_tags(python, platforms=["win_amd64"])]
    supported += [str(t) for t in tags.compatible_tags(python, platforms=["win_amd64"])]
    best = None
    for f in files:
        if not f["filename"].endswith(".whl"):
            continue
        py, abi, plat = f["filename"][:-4].split("-")[-3:]
        ranks = [supported.index(f"{a}-{b}-{c}") for a in py.split(".") for b in abi.split(".")
                 for c in plat.split(".") if f"{a}-{b}-{c}" in supported]
        if ranks and (best is None or min(ranks) < best[0]):
            best = (min(ranks), f)
    if best is None:
        raise SystemExit(f"Нет колеса для Windows x64: {files[0]['filename'] if files else '?'}")
    return best[1]


def wheel_entry(name, version):
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json") as response:
        f = best_wheel(json.load(response)["urls"])
    return {"name": f["filename"], "kind": "wheel", "url": f["url"], "size": f["size"],
            "sha256": f["digests"]["sha256"]}


def model_entry():
    local = ROOT / "models" / MODEL_NAME
    data = local.read_bytes() if local.exists() else urllib.request.urlopen(MODEL_URL).read()
    if hashlib.md5(data).hexdigest() != MODEL_MD5:
        raise SystemExit(f"MD5 {MODEL_NAME} не совпала с опубликованной в rembg")
    return {"name": MODEL_NAME, "kind": "model", "url": MODEL_URL, "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def build():
    files = [wheel_entry(name, version) for name, version in sorted(component_dists().items())]
    return {"files": files + [model_entry()]}


if __name__ == "__main__":
    manifest = build()
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    total = sum(f["size"] for f in manifest["files"])
    print(f"{MANIFEST}: {len(manifest['files'])} файлов, {total / 1024 / 1024:.0f} МБ")
