import hashlib

import pytest

from scripts.kaggle_preflight import asset_requests, checked_file


def test_download_plan_uses_registered_revisions_and_windows_paths():
    manifest = {"models": {"qwen": {"repository": "org/weights", "revision": "weight-revision",
        "tokenizer_repository": "org/tokenizer", "tokenizer_revision": "tokenizer-revision",
        "files": [{"file": "models\\qwen\\x.gguf", "bytes": 3, "sha256": "abc"},
                  {"file": "models\\qwen\\tokenizer\\tokenizer.json", "bytes": 4, "sha256": "def"}]}}}
    plan = asset_requests(manifest)
    assert plan[0]["file"] == "models/qwen/x.gguf"
    assert "/resolve/weight-revision/" in plan[0]["url"]
    assert "/resolve/tokenizer-revision/" in plan[1]["url"]
    manifest["models"]["qwen"]["files"][0]["file"] = "models/qwen/../../secret"
    with pytest.raises(ValueError, match="destination"):
        asset_requests(manifest)


def test_asset_integrity_rejects_same_size_wrong_bytes(tmp_path):
    file = tmp_path / "asset"
    file.write_bytes(b"abc")
    spec = {"bytes": 3, "sha256": hashlib.sha256(b"abc").hexdigest()}
    assert checked_file(file, spec)
    file.write_bytes(b"abd")
    assert not checked_file(file, spec)
