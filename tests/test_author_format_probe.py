import json
from types import SimpleNamespace

import pytest

from eval import development_author_format as driver
from eval.author_format_probe import AlifAuthorTokenizer, answer, author_template
from eval.memory_gate import item_hash
from eval.timed_probe_cached import answer as original_answer

HISTORY = [{"role": "user", "content": "Use a formal tone.", "timestamp": "2026-11-20T08:00:00+05:00"}]
PROBE = {"id": "probe", "question": "Use a formal tone?", "timestamp": "2026-11-20T10:00:00+05:00",
         "options": [{"id": "yes", "text": "Yes"}, {"id": "no", "text": "No"}]}


class Client:
    def __init__(self, model):
        self.settings = SimpleNamespace(model=model, prompt_format="plain_roles", tokenizer_path="unused")
        self.tokenizer = AlifAuthorTokenizer("unused", "plain_roles")
        self.calls = []

    def call(self, messages, **kwargs):
        self.calls.append((messages, kwargs))
        return {"message": {"content": json.dumps({"answer": "yes"})}}


def test_qwen_request_is_identical_to_registered_original_path():
    before, after = Client("anchor-qwen"), Client("anchor-qwen")
    assert original_answer(before, HISTORY, "", PROBE, "en", 1) == answer(after, HISTORY, "", PROBE, "en", 1)
    assert before.calls == after.calls


def test_alif_envelope_and_bos_are_in_token_count_and_version():
    tokenizer = AlifAuthorTokenizer("unused", "plain_roles")
    tokenizer.count = lambda text: len(text.encode("utf-8"))
    messages = [{"role": "user", "content": "example"}]
    template, digest = author_template()
    expected = "<|begin_of_text|>"+template.format("USER:\nexample\n\nASSISTANT:\n", "")
    assert tokenizer.raw_prompt(messages) == expected
    assert tokenizer.chat_count(messages) == len(expected.encode("utf-8"))
    client = Client("anchor-alif")
    answer(client, HISTORY, "", PROBE, "en", 1)
    assert client.calls[0][1]["prompt_version"].endswith(":alif-author-alpaca-bos:"+digest)
    assert client.calls[0][1]["temperature"] == 0
    assert client.calls[0][1]["max_tokens"] == 32


def test_reuse_preserves_a_recorded_failure_and_refuses_changed_prefix(tmp_path, monkeypatch):
    item = {"id": "fixture", "scenario_id": "scenario", "language": "en",
            "probes": [{"id": "p0", "answer": "no"}]}
    row = {"item_id": "fixture", "scenario_id": "scenario", "language": "en", "probe_id": "p0",
           "item_sha256": item_hash(item), "gold": "no", "predicted": None, "correct": False,
           "error": "ModelUnavailable", "model": "anchor-qwen", "stage": "development_full_history",
           "study_sha256": "original-study", "context_version": "timed_v2"}
    source = tmp_path / "source.jsonl"
    source.write_text(json.dumps(row)+"\n", encoding="utf-8")
    study = tmp_path / "study.json"
    study.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(driver, "REUSED", source)
    monkeypatch.setattr(driver, "STUDY", study)
    monkeypatch.setattr(driver, "OUT", tmp_path / "new")
    monkeypatch.setattr(driver, "accepted_items", lambda: [item])
    registration = {"qwen_reuse": {"source": "source.jsonl", "row_sha256": {"fixture/p0": item_hash(row)}}}
    driver.seed_reuse(registration)
    target = driver.OUT / "dev_qwen_full_history.jsonl"
    saved = target.read_bytes()
    actual = json.loads(saved)
    assert actual["correct"] is False and actual["error"] == "ModelUnavailable"
    driver.seed_reuse(registration)
    assert target.read_bytes() == saved
    actual["predicted"] = "no"
    target.write_text(json.dumps(actual)+"\n", encoding="utf-8")
    changed = target.read_bytes()
    with pytest.raises(ValueError, match="missing or changed"):
        driver.seed_reuse(registration)
    assert target.read_bytes() == changed
