from copy import deepcopy

from app.core.config import ROOT
from eval.common import read_jsonl
from scripts.check_memory_scenarios import validate_scenarios


def aligned_fixture():
    items = read_jsonl(ROOT / "data/dev/memory.jsonl")
    return [x for x in items if x["scenario_id"] == items[0]["scenario_id"]]


def test_aligned_development_stories_and_soft_length_targets():
    report = validate_scenarios(aligned_fixture())
    assert report["errors"] == [] and not report["human_review_verified"]
    assert all(m["tokens"] is None for m in report["measurements"].values())


def test_mismatched_translation_scope_and_expiry_are_reported():
    rows = deepcopy(aligned_fixture())
    rows[-1]["probes"][0]["answer"] = next(o["id"] for o in rows[-1]["probes"][0]["options"]
                                           if o["id"] != rows[-1]["probes"][0]["answer"])
    assert any("differ" in message for message in validate_scenarios(rows)["errors"])
    temporary = next(rule for rule in rows[0]["gold_items"] if rule["resolved_gold"]["valid_until"])
    temporary["resolved_gold"]["valid_until"] = temporary["resolved_gold"]["valid_from"]
    assert any("date resolver" in message for message in validate_scenarios(rows)["errors"])
