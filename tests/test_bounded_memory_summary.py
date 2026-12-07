import json
from types import SimpleNamespace

import pytest

from eval.bounded_retained_clock import MAX_CHARACTERS, MAX_ENTRIES, MAX_GENERATION_TOKENS, summarise


def fixture_client(entries):
    calls = []
    def call(messages, **kwargs):
        calls.append(kwargs)
        return {"message": {"content": json.dumps({"entries": entries})}, "cap_hit": False}
    return SimpleNamespace(call=call, tokenizer=SimpleNamespace(count=len)), calls


def history():
    return [{"role": "user", "content": "Do not CC the manager today.", "timestamp": "2026-11-20T09:00:00+05:00"}]


def test_bounded_summary_retains_source_clock_and_limits_generation():
    client, calls = fixture_client([{"source_turn": 0, "text": "Do not CC the manager today."}])
    value = summarise(client, history(), [], [history()[0]["timestamp"]], "M1", 1024, 1)
    assert len(value["entries"]) == 1
    assert value["max_retained_tokens"] <= 1024
    assert calls[0]["max_tokens"] <= MAX_GENERATION_TOKENS
    assert calls[0]["schema"]["properties"]["entries"]["maxItems"] == MAX_ENTRIES


@pytest.mark.parametrize("entries", [
    [{"source_turn": 0, "text": "x"*(MAX_CHARACTERS+1)}],
    [{"source_turn": 0, "text": "short"}]*(MAX_ENTRIES+1),
])
def test_bounded_shape_is_checked_even_if_runtime_ignores_schema(entries):
    client, _ = fixture_client(entries)
    with pytest.raises(ValueError, match="bounded shape"):
        summarise(client, history(), [], [history()[0]["timestamp"]], "M1", 1024, 1)
