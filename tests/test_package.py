"""Упаковка релиза: переносимый ZIP, установщик и контрольные суммы."""
import hashlib
import zipfile

import package


def fake_build(tmp_path):
    dist = tmp_path / "dist" / "OmniConvert"
    (dist / "_internal").mkdir(parents=True)
    (dist / "OmniConvert.exe").write_bytes(b"exe")
    (dist / "_internal" / "lib.dll").write_bytes(b"lib")
    return dist


def test_portable_zip_holds_the_program_folder(tmp_path):
    archive = package.portable_zip(fake_build(tmp_path), "1.2.3", tmp_path / "release")
    assert archive.name == "OmniConvert-1.2.3-portable.zip"
    with zipfile.ZipFile(archive) as z:
        assert sorted(z.namelist()) == ["OmniConvert/OmniConvert.exe", "OmniConvert/_internal/lib.dll"]


def test_checksums_are_written_in_sha256sum_format(tmp_path):
    files = []
    for name in ("a.zip", "b-setup.exe"):
        (tmp_path / name).write_bytes(name.encode())
        files.append(tmp_path / name)
    sums = package.write_checksums(files, tmp_path / "SHA256SUMS.txt")
    lines = sums.read_text(encoding="ascii").splitlines()
    assert lines == [f"{hashlib.sha256(f.name.encode()).hexdigest()}  {f.name}" for f in files]


def test_version_comes_from_a_tag():
    assert package.version_from_ref("refs/tags/v1.4.0") == "1.4.0"
    assert package.version_from_ref("refs/heads/main") == "0.0.0"
