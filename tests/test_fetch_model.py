import hashlib

import pytest

import fetch_model


def test_model_is_saved_only_when_its_checksum_matches(tmp_path):
    source = tmp_path / "source.onnx"
    source.write_bytes(b"model")
    target = tmp_path / "models" / "model.onnx"
    url = source.as_uri()

    with pytest.raises(fetch_model.DownloadError):
        fetch_model.download(url, "0" * 32, target)
    assert not target.parent.exists() or list(target.parent.iterdir()) == []

    fetch_model.download(url, hashlib.md5(b"model").hexdigest(), target)
    assert target.read_bytes() == b"model"


def test_existing_model_with_the_right_checksum_is_not_downloaded_again(tmp_path):
    target = tmp_path / "model.onnx"
    target.write_bytes(b"model")
    fetch_model.download("file:///no/such/file", hashlib.md5(b"model").hexdigest(), target)
    assert target.read_bytes() == b"model"
