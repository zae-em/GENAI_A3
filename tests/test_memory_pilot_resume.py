import json
import sqlite3
from types import SimpleNamespace

import pytest

from eval import run_memory_pilot as pilot
from eval.memory_gate import LANGUAGES, item_hash, observations, selection


def fixture_items():
    return [{"id": f"fixture-{n}-{lang}", "scenario_id": f"fixture-{n}", "language": lang,
             "probes": [{"id": f"p{i}", "answer": "a"} for i in range(9)]}
            for n in range(5) for lang in LANGUAGES]


def fixture_rows(items, model, wrong_language=None):
    for item in items:
        for probe in item["probes"]:
            success = item["language"] != wrong_language
            yield {"item_id": item["id"], "scenario_id": item["scenario_id"], "language": item["language"],
                   "probe_id": probe["id"], "gold": probe["answer"], "predicted": "a" if success else None,
                   "stage": "development_full_history", "model": f"anchor-{model}", "correct": success,
                   "error": None if success else "FixtureError", "item_sha256": item_hash(item)}


def save_rows(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def test_development_gate_requires_both_complete_matched_candidates(tmp_path):
    items = fixture_items()
    save_rows(tmp_path / "dev_qwen_full_history.jsonl", fixture_rows(items, "qwen"))
    alif = tmp_path / "dev_alif_full_history.jsonl"
    save_rows(alif, list(fixture_rows(items, "alif"))[:-1])
    assert selection(items, tmp_path)["selected_model"] is None
    save_rows(alif, fixture_rows(items, "alif", wrong_language="ru"))
    assert selection(items, tmp_path)["selected_model"] == "qwen"
    save_rows(alif, fixture_rows(items, "alif"))
    assert selection(items, tmp_path)["status"] == "tie_requires_student_decision"


def test_development_checkpoint_rejects_duplicate_or_changed_rows(tmp_path):
    items = fixture_items()
    rows = list(fixture_rows(items[:1], "qwen"))
    path = tmp_path / "rows.jsonl"
    save_rows(path, rows + [rows[0]])
    with pytest.raises(ValueError, match="duplicate"):
        observations(items, "qwen", path)
    save_rows(path, [dict(rows[0], item_sha256="wrong")])
    with pytest.raises(ValueError, match="integrity"):
        observations(items, "qwen", path)


def test_full_study_cannot_use_unapproved_protocol():
    with pytest.raises(ValueError, match="approval"):
        pilot.validate_design([], {"approved_by_students": False}, [])


def test_saved_model_failure_is_reused_without_repeating_inference(tmp_path, monkeypatch):
    item = {"id": "fixture", "scenario_id": "fictional", "language": "en", "history": [],
            "compaction_timestamp": "2026-01-01T00:00:00+00:00", "probes": [{
                "id": "q", "timestamp": "2026-01-02T00:00:00+00:00", "question": "Example?",
                "answer": "a", "failure_type": "loss"}]}
    client = SimpleNamespace(tokenizer=SimpleNamespace(count=lambda text: len(text.split())))
    settings = SimpleNamespace(keep_last_turns=4, memory_budget=1024)
    calls = []
    def compact(*args, mode, seed, **kwargs):
        calls.append(("summary", mode, seed))
        return {"text": "Fixture", "cap_hit": False}
    def ask(*args):
        calls.append(("answer",))
        if len(calls) == 1:
            raise RuntimeError("fixture provider failure")
        return "a", ["a", "b"]
    monkeypatch.setattr(pilot, "extracted_rules", lambda i, c: ([], []))
    monkeypatch.setattr(pilot, "compact_text", compact)
    monkeypatch.setattr(pilot, "answer", ask)
    path = tmp_path / "checkpoint.db"
    with sqlite3.connect(path) as db:
        journal = pilot.Journal(db, {"model": "fixture"})
        pilot.run_item(item, client, settings, journal)
        assert len(journal.records("probe")) == 7
        assert len(journal.records("summary")) == 6
        assert sum(row["error"] == "RuntimeError" for row in journal.records("probe")) == 1
    initial = list(calls)
    with sqlite3.connect(path) as db:
        pilot.run_item(item, client, settings, pilot.Journal(db, {"model": "fixture"}))
        assert calls == initial
        with pytest.raises(ValueError, match="different inputs"):
            pilot.Journal(db, {"model": "another-fixture"})


def test_interrupted_stage_does_not_leave_a_false_completed_record(tmp_path):
    with sqlite3.connect(tmp_path / "fixture.db") as db:
        journal = pilot.Journal(db, {})
        def interrupted():
            raise KeyboardInterrupt
        with pytest.raises(KeyboardInterrupt):
            journal.once(["stage"], interrupted)
        assert journal.once(["stage"], lambda: {"recovered": True}) == {"recovered": True}
