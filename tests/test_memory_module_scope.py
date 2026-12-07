import json

import pytest

from eval import memory_module
from scripts import analyze_memory_module


def test_bilingual_selection_never_adds_a_third_language(tmp_path, monkeypatch):
    data = tmp_path / "dev"
    data.mkdir()
    items = [{"id": f"{scenario}-{lang}", "scenario_id": scenario, "language": lang}
             for scenario, languages in (("b", ("en", "ur")), ("a", ("en", "ur", "ru")))
             for lang in languages]
    (data / "memory.jsonl").write_text("\n".join(json.dumps(i) for i in items), encoding="utf-8")
    monkeypatch.setattr(memory_module, "DATA", tmp_path)
    monkeypatch.setattr("eval.run_reviewed.verify_freeze", lambda: None)
    assert [i["id"] for i in memory_module.selected_items()] == ["a-en", "a-ur"]


def test_no_matched_reviewed_pair_is_an_error(tmp_path, monkeypatch):
    data = tmp_path / "dev"
    data.mkdir()
    (data / "memory.jsonl").write_text(json.dumps({"id": "a-en", "scenario_id": "a", "language": "en"}), encoding="utf-8")
    monkeypatch.setattr(memory_module, "DATA", tmp_path)
    monkeypatch.setattr("eval.run_reviewed.verify_freeze", lambda: None)
    with pytest.raises(ValueError, match="No accepted matched"):
        memory_module.selected_items()


def test_pending_report_contains_only_the_registered_languages(monkeypatch):
    monkeypatch.setattr(analyze_memory_module, "baseline_rows", lambda items: [])
    items = [{"id": lang, "language": lang, "probes": [{"id": "fixture-probe"}]} for lang in ("en", "ur")]
    study = {"languages": ["en", "ur"], "conditions": ["M0", "M1", "M2"],
             "summary_seeds": [1, 2, 3], "configuration": {"runtime": "ollama"}, "limitations": []}
    result = analyze_memory_module.analyse(items, [], study, [], [], [])
    assert result["status"] == "incomplete_development_calibration"
    assert {r["language"] for r in result["rows"]} == {"en", "ur"}
    assert all(r["mean"] is None for r in result["rows"])


def test_summary_lexical_checks_do_not_claim_semantic_truth():
    items = [{"id": "fixture", "language": "en", "history": [{"content": "Use old@example.test"}]}]
    preps = [{"key": ["summary", "fixture", "M1", 1], "error": None,
              "value": {"entries": [{"source_turn": 0, "text": "Use new@example.test for 讨论"}]}}]
    value = analyze_memory_module.lexical_summary_audit(items, preps)
    assert value["by_language"]["en"]["entries_with_new_email"] == 1
    assert value["by_language"]["en"]["entries_with_new_cjk_characters"] == 1
    assert "not a semantic hallucination rate" in value["interpretation"]
