"""Упаковывает собранную программу в релиз: python scripts/package.py [версия]

В папке release появляются установщик Inno Setup, переносимый ZIP и SHA256SUMS.txt.
Без версии она берётся из тега (GITHUB_REF=refs/tags/v1.2.3), иначе 0.0.0.
"""
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist" / "OmniConvert"
RELEASE = ROOT / "release"
SCRIPT = ROOT / "installer" / "OmniConvert.iss"
ISCC_PLACES = [
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
    Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6" / "ISCC.exe",
    Path(os.environ.get("ProgramFiles", "")) / "Inno Setup 6" / "ISCC.exe",
]


def version_from_ref(ref):
    prefix = "refs/tags/v"
    return ref[len(prefix):] if ref.startswith(prefix) else "0.0.0"


def portable_zip(dist, version, out):
    out.mkdir(parents=True, exist_ok=True)
    archive = out / f"OmniConvert-{version}-portable.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(dist.rglob("*")):
            if path.is_file():
                z.write(path, Path("OmniConvert") / path.relative_to(dist))
    return archive


def iscc():
    found = shutil.which("ISCC") or next((str(p) for p in ISCC_PLACES if p.is_file()), None)
    if not found:
        raise SystemExit("Не найден ISCC.exe: установите Inno Setup 6")
    return found


def installer(dist, version, out):
    subprocess.run([iscc(), "/Q", f"/DAppVersion={version}", f"/DSourceDir={dist}", f"/DOutputDir={out}",
                    str(SCRIPT)], check=True)
    return out / f"OmniConvert-{version}-setup.exe"


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def write_checksums(files, target):
    """Формат sha256sum: проверяется командой sha256sum -c SHA256SUMS.txt."""
    target.write_text("".join(f"{sha256(f)}  {f.name}\n" for f in files), encoding="ascii", newline="\n")
    return target


def main(version):
    if not (DIST / "OmniConvert.exe").is_file():
        raise SystemExit(f"Нет сборки {DIST}: сначала python -m PyInstaller OmniConvert.spec")
    shutil.rmtree(RELEASE, ignore_errors=True)
    files = [installer(DIST, version, RELEASE), portable_zip(DIST, version, RELEASE)]
    write_checksums(files, RELEASE / "SHA256SUMS.txt")
    for f in files:
        print(f"{f.name}: {f.stat().st_size / 1024 / 1024:.1f} МБ")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else version_from_ref(os.environ.get("GITHUB_REF", "")))
