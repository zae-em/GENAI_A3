import json

import pytest

from eval import memory_module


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
