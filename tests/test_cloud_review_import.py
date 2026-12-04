import json

import pytest

from app.review.records import item_hash
from app.review.workflow import MEMBERS
from scripts.sync_cloud_reviews import decode_event


def event(item, phase, payload):
    return {"event_id": "fictional-fixture-event", "round_id": "fixture-round", "member_id": "23i-0526",
            "case_id": item["id"], "source_sha256": item_hash(item), "phase": phase,
            "payload_json": json.dumps(payload | {"confirmed_self": True, "checked_source": True}), "created_at": "2026-12-04T10:00:00+00:00"}


def test_cloud_import_preserves_real_original_choice_and_does_not_grant_acceptance():
    item = {"id": "fictional-import-fixture", "component": "agent", "language": "en", "split": "test", "fictional": True}
    row = event(item, "answer", {"tool": "add_task", "approval_needed": False})
    filename, record = decode_event(row, "fixture-round", {item["id"]: (item, "23i-0526")})
    assert filename == "blind_labels.jsonl" and record["reviewer"] == MEMBERS["23i-0526"]
    assert record["labels"] == {"tool": "add_task", "approval_needed": False} and "accepted" not in record
    filename, concern = decode_event(event(item, "review", {"decision": "unsure", "reason": "unsure", "checked": True}), "fixture-round", {item["id"]: (item, "23i-0526")})
    assert filename == "reviews.jsonl" and concern["accepted"] is False and concern["checked_units"] == []


def test_cloud_import_rejects_stale_wrong_member_and_unchecked_language():
    item = {"id": "fictional-import-fixture", "component": "agent", "language": "ur", "split": "test", "fictional": True}
    lookup = {item["id"]: (item, "23i-0526")}
    row = event(item, "review", {"decision": "accept", "checked": True, "language_checks": {}})
    with pytest.raises(ValueError, match="language"):
        decode_event(row, "fixture-round", lookup)
    with pytest.raises(ValueError, match="Source changed"):
        decode_event(row | {"source_sha256": "wrong"}, "fixture-round", lookup)
    with pytest.raises(ValueError, match="wrongly assigned"):
        decode_event(row | {"member_id": "23i-0756"}, "fixture-round", lookup)


def test_memory_import_preserves_actual_answers_and_rejects_missing_options():
    item = {"id": "memory-import-fixture", "component": "memory", "language": "en", "split": "dev", "fictional": True,
            "probes": [{"id": "p", "options": [{"id": "yes"}, {"id": "no"}]}]}
    lookup = {item["id"]: (item, "23i-0526")}
    filename, row = decode_event(event(item, "answer", {"probe_answers": {"p": "no"}}), "fixture-round", lookup)
    assert filename == "blind_labels.jsonl" and row["labels"] == {"probe_answers": {"p": "no"}}
    with pytest.raises(ValueError, match="Incomplete memory"):
        decode_event(event(item, "answer", {"probe_answers": {}}), "fixture-round", lookup)
    with pytest.raises(ValueError, match="Invalid memory"):
        decode_event(event(item, "answer", {"probe_answers": {"p": "invented"}}), "fixture-round", lookup)
