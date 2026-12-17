import hashlib

import pytest

import fetch_model


def entry(data, url):
    return {"name": "model.onnx", "kind": "model", "url": url, "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def test_model_is_saved_only_when_its_checksum_matches(tmp_path):
    source = tmp_path / "source.onnx"
    source.write_bytes(b"model")
    target = tmp_path / "models" / "model.onnx"
    url = source.as_uri()

    with pytest.raises(fetch_model.DownloadError):
        fetch_model.download(dict(entry(b"model", url), sha256="0" * 64), target)
    assert not target.parent.exists() or list(target.parent.iterdir()) == []

    fetch_model.download(entry(b"model", url), target)
    assert target.read_bytes() == b"model"


def test_existing_model_with_the_right_checksum_is_not_downloaded_again(tmp_path):
    target = tmp_path / "model.onnx"
    target.write_bytes(b"model")
    fetch_model.download(entry(b"model", "file:///no/such/file"), target)
    assert target.read_bytes() == b"model"


def test_model_entry_comes_from_the_component_manifest():
    assert fetch_model.model_entry()["name"] == "isnet-general-use.onnx"
