"""Short review context must quote actual source messages, never invent easier gold keys."""
import copy
import json

from app.review.records import read_records
from scripts.export_cloud_review_batch import memory_review_probes
from scripts.sync_cloud_reviews import ROOT


def test_each_short_fact_is_an_exact_source_message_and_does_not_export_answer_fields():
    rows = read_records(ROOT / "data/dev/memory.jsonl")
    masters = {row["scenario_id"]: row for row in rows if row["language"] == "en"}
    before = json.dumps(rows, sort_keys=True)
    for row in rows:
        probes = memory_review_probes(row, masters[row["scenario_id"]])
        assert len(probes) == len(row["probes"])
        assert {fact["id"] for probe in probes for fact in probe["facts"]} == {row["history"][rule["source_turn"]]["id"] for rule in row["gold_items"]}
        for probe, original in zip(probes, row["probes"], strict=True):
            assert probe["question"] == original["question"] and probe["timestamp"] == original["timestamp"]
            assert "answer" not in probe and "failure_type" not in probe
            assert len(probe["facts"]) in (1, 2)
            for fact in probe["facts"]:
                source = next(turn for turn in row["history"] if turn["id"] == fact["id"])
                assert fact["content"] == source["content"] and fact["timestamp"] == source["timestamp"]
                assert set(fact) == {"id", "content", "english", "timestamp"}
    assert json.dumps(rows, sort_keys=True) == before


def test_corrected_value_question_keeps_both_original_and_correction_and_unknown_templates_keep_context():
    rows = read_records(ROOT / "data/dev/memory.jsonl")
    english = next(row for row in rows if row["language"] == "en")
    probes = memory_review_probes(english, english)
    assert len(probes[6]["facts"]) == 2
    assert "14:00" in probes[6]["facts"][0]["content"] and "16:00" in probes[6]["facts"][1]["content"]
    unknown = copy.deepcopy(english) | {"id": "unrecognised-template-en"}
    assert len(memory_review_probes(unknown, unknown)[0]["facts"]) == len(unknown["gold_items"])
