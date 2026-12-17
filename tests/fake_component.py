"""Маленький ненастоящий компонент удаления фона: колесо с одним модулем и «модель»."""
import hashlib
import json
import zipfile


def wheel(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return path


def entry(path, kind):
    data = path.read_bytes()
    return {"name": path.name, "kind": kind, "url": path.as_uri(), "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def files(folder):
    folder.mkdir(parents=True, exist_ok=True)
    lib = wheel(folder / "fakebg-1.0-py3-none-any.whl", {
        "fakebg/__init__.py": "VALUE = 42\n",
        "fakebg-1.0.dist-info/METADATA": "Name: fakebg\nVersion: 1.0\n",
    })
    model = folder / "isnet-general-use.onnx"
    model.write_bytes(b"model" * 1000)
    return [entry(lib, "wheel"), entry(model, "model")]


def manifest(folder):
    path = folder / "manifest.json"
    path.write_text(json.dumps({"files": files(folder)}), encoding="utf-8")
    return path
