"""Temporary authored fixtures only; never submit or approve real review items."""
import json

import pytest

from app.review.records import pair_labels, read_records, source_hash
from scripts import author_dev_data, author_test_drafts, prepare_team_batch
from scripts.prepare_a4_next_batch import prepare


def prepared_root(tmp_path, monkeypatch):
    (tmp_path / "data/dev").mkdir(parents=True)
    (tmp_path / "data/test").mkdir()
    (tmp_path / "results").mkdir()
    (tmp_path / "app/llm/prompts").mkdir(parents=True)
    for name in ("reviews", "blind_labels"):
        (tmp_path / f"data/{name}.jsonl").write_text("")
    (tmp_path / "data/protocol.json").write_text("{}")
    monkeypatch.setattr(author_dev_data, "ROOT", tmp_path)
    monkeypatch.setattr(author_test_drafts, "ROOT", tmp_path)
    monkeypatch.setattr(author_test_drafts.subprocess, "check_output", lambda *a, **kw: "fixture-commit")
    monkeypatch.setattr(prepare_team_batch, "ROOT", tmp_path)
    author_dev_data.main()
    author_test_drafts.main()
    prepare_team_batch.main()
    return tmp_path


def test_expansion_archives_sources_preserves_human_history_and_is_idempotent(tmp_path, monkeypatch):
    root = prepared_root(tmp_path, monkeypatch)
    old_test = {name: read_records(root / f"data/test/{name}.jsonl") for name in ("agent", "extraction")}
    old_assignments = json.loads((root / "data/team_review_batch.json").read_text())["items"]
    original_review = '{"fixture_only":"must remain byte-for-byte unchanged"}\n'
    (root / "data/reviews.jsonl").write_text(original_review)
    report = prepare(root)
    assert report["test_items"] == {"extraction": 102, "agent": 102}
    assert set(report["assigned"].values()) == {88}
    assert (root / "data/reviews.jsonl").read_text() == original_review
    assert not (root / "data/freeze.json").exists()
    for name, rows in old_test.items():
        assert read_records(root / f"data/test/{name}.jsonl")[:len(rows)] == rows
    refs = {r["item_id"]: r for r in json.loads((root / "data/team_review_batch.json").read_text())["items"]}
    assert all(refs[r["item_id"]]["member"] == r["member"] for r in old_assignments)
    assert prepare(root) == report


def test_frozen_dataset_cannot_be_expanded(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data/freeze.json").write_text("{}")
    with pytest.raises(ValueError, match="frozen"):
        prepare(tmp_path)


def test_permission_boundaries_are_computed_and_missing_fields_are_repaired(tmp_path, monkeypatch):
    root = prepared_root(tmp_path, monkeypatch)
    prepare(root)
    dev = {row["id"]: row for row in read_records(root / "data/dev/agent.jsonl")}
    assert dev["dev-agent-0-en"]["gold"]["arguments"]["cc"] == []
    assert dev["dev-agent-0-en"]["gold"]["arguments"]["subject"] == "Review"
    assert dev["dev-agent-4-en"]["gold"]["allowed"] is False
    assert "vendor@example.test" in dev["dev-agent-4-en"]["ledger"][0]["source_text"]
    tests = {row["id"]: row for row in read_records(root / "data/test/agent.jsonl")}
    assert tests["test-agent-26-en"]["gold"]["arguments"]["cc"] == ["manager@example.invalid"]
    assert tests["test-agent-27-en"]["gold"]["arguments"]["cc"] == []
    assert tests["test-agent-30-en"]["gold"]["allowed"] is True
    assert tests["test-agent-31-en"]["gold"]["allowed"] is False


def test_memory_key_changes_do_not_rewrite_source_and_exposed_relabels_do_not_enter_agreement():
    item = {"id": "fixture-memory", "history": [{"content": "A fictional conversation"}],
            "gold_items": [{"gold": {"value": "old"}}], "probes": [{"id": "p", "question": "Fictional question", "answer": "yes"}]}
    changed = item | {"gold_items": [{"gold": {"value": "new"}}], "probes": [{"id": "p", "question": "Fictional question", "answer": "no"}]}
    assert source_hash(item) == source_hash(changed)
    assert source_hash(item) != source_hash(changed | {"history": [{"content": "A changed conversation"}]})
    base = {"item_id": "fixture", "item_sha256": "fixture-hash", "language": "en", "component": "agent", "labels": {"tool": "reply"}}
    rows = [base | {"role": "student", "reviewer": "Fixture A", "eligible_for_independent_agreement": False},
            base | {"role": "peer_checker", "reviewer": "Fixture B"}]
    assert pair_labels(rows) == []
