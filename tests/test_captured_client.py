import json

import pytest

from app.llm.client import ModelUnavailable
from eval.captured_client import CapturedClient


class Fixture:
    def __init__(self, fail=False):
        self.calls = 0
        self.fail = fail

    def call(self, messages, **kwargs):
        self.calls += 1
        if self.fail:
            raise ModelUnavailable("fixture failure")
        return {"message": {"content": "invalid summary JSON retained as raw output"}, "cap_hit": True,
                "input_tokens": 11, "output_tokens": 7, "configuration": {"tokenizer_path": "private fixture path"}}


def test_exact_completed_request_is_not_repeated_after_restart(tmp_path):
    fixture = Fixture()
    path = tmp_path / "responses.jsonl"
    request = [{"role": "user", "content": "fictional fixture"}]
    kwargs = {"purpose": "compaction", "prompt_version": "fixture", "seed": 1, "max_tokens": 12}
    result = CapturedClient(fixture, path, "study").call(request, **kwargs)
    assert CapturedClient(fixture, path, "study").call(request, **kwargs) == result
    assert fixture.calls == 1
    saved = json.loads(path.read_text())
    assert saved["response"]["message"]["content"].startswith("invalid")
    assert "private fixture path" not in path.read_text()
    CapturedClient(fixture, path, "study").call(request, **dict(kwargs, seed=2))
    assert fixture.calls == 2


def test_failed_request_is_replayed_as_failure_not_retried(tmp_path):
    fixture = Fixture(fail=True)
    path = tmp_path / "responses.jsonl"
    for _ in range(2):
        with pytest.raises(ModelUnavailable):
            CapturedClient(fixture, path, "study").call([], purpose="probe", prompt_version="fixture")
    assert fixture.calls == 1
    with pytest.raises(ValueError, match="another study"):
        CapturedClient(fixture, path, "other study")
