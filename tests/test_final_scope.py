import hashlib
import json

import pytest

from scripts import a4_scope


def put(root, name, value):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def scope():
    return {"dataset": "data/available_eval", "results": "results/a4",
            "reviewer_ids": ["23i-0684", "23i-0526"]}


def test_latest_scope_overrides_historical_expansion(tmp_path, monkeypatch):
    monkeypatch.setattr(a4_scope, "ROOT", tmp_path)
    put(tmp_path, "docs/authorizations.json",
        {"include_abdullah_actual_reviews": {"approved": True}, "current_analysis_scope": scope()})
    assert a4_scope.current_scope()["results"] == "results/a4"


def test_invalid_current_cohort_fails_instead_of_falling_back(tmp_path, monkeypatch):
    monkeypatch.setattr(a4_scope, "ROOT", tmp_path)
    invalid = scope()
    invalid["reviewer_ids"].append("23i-0756")
    put(tmp_path, "docs/authorizations.json", {"current_analysis_scope": invalid})
    with pytest.raises(ValueError, match="two-reviewer freeze"):
        a4_scope.current_scope()


def test_closed_history_refuses_changed_observations(tmp_path, monkeypatch):
    monkeypatch.setattr(a4_scope, "ROOT", tmp_path)
    put(tmp_path, "docs/authorizations.json", {"current_analysis_scope": scope()})
    freeze = put(tmp_path, "data/available_eval/freeze.json", {"fixture": "not research data"})
    rows = put(tmp_path, "results/a4_memory_v4/dev_qwen_full_history.jsonl", {"fixture": "saved"})
    put(tmp_path, "results/a4_closeout/final_scope_audit.json",
        {"status": "closed_available_evidence", "analysis_source": "results/a4",
         "excluded_reviewer_ids": ["23i-0756"], "new_human_collection_allowed": False,
         "historical_development_capture_stopped": True,
         "component_freeze_sha256": hashlib.sha256(freeze.read_bytes()).hexdigest(),
         "historical_captures": {"qwen": {"sha256_canonical_lf": hashlib.sha256(rows.read_bytes()).hexdigest()}}})
    assert a4_scope.closed_historical_development()
    rows.write_text('changed', encoding="utf-8")
    with pytest.raises(ValueError, match="observations changed"):
        a4_scope.closed_historical_development()
