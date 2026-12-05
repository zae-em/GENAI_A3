"""Check real review coverage and exact reuse, then prepare commands without running models.

Never copies a person's answers into another person's records or infers a human signoff.
"""
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone

from app.review.team import SHORT_NAMES, entries, state
from scripts.sync_cloud_reviews import ROOT


def comparable_input(item):
    value = {"component": item["component"], "language": item["language"], "split": item["split"]}
    if item["component"] == "extraction":
        value.update(text=item["text"], timestamp=item["timestamp"])
    elif item["component"] == "agent":
        value.update(request=item["request"], ledger=item["ledger"], now=item["now"])
    else:
        value.update(history=item["history"], compaction_timestamp=item["compaction_timestamp"],
                     probes=[{k: v for k, v in probe.items() if k not in {"answer", "failure_type"}} for probe in item["probes"]])
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def main():
    batch, _items, _groups = entries(ROOT)
    protocol = json.loads((ROOT / "data/protocol.json").read_text())
    source_member = "23i-0684"
    source = state(ROOT, source_member)
    accepted_sources = {}
    for _path, item, _ref in source["accepted"]:
        accepted_sources.setdefault(comparable_input(item), []).append(item)
    members, candidates, memory = {}, [], {}
    remaining = []
    for member, short in SHORT_NAMES.items():
        current = state(ROOT, member)
        members[short] = {name: len(current[name]) for name in ("assigned", "accepted", "flagged", "waiting")}
        memory[short] = [item["id"] for _path, item, _ref in current["accepted"] if item["component"] == "memory" and item["split"] == "dev"]
        for _path, item, _ref in current["waiting"]:
            remaining.append({"id": item["id"], "owner": short, "component": item["component"], "language": item["language"], "split": item["split"]})
            if member != source_member:
                for original in accepted_sources.get(comparable_input(item), []):
                    candidates.append({"source": original["id"], "target": item["id"], "original_reviewer": "Muhammad Zaeem",
                                       "meaning": "Same input only; never an independent review by another member"})
    flagged_reasons = Counter()
    for _path, item, _ref in source["flagged"]:
        rows = [r for r in source["reviews"] if r.get("item_id") == item["id"] and r.get("reviewer") == "Muhammad Zaeem"]
        if rows:
            flagged_reasons[rows[-1].get("comment", "unspecified")] += 1
    commands = [
        {"stage": "development_model_comparison", "command": [sys.executable, "-m", "eval.run_pilot", "--development", "--full-history-only", "--data", "data/dev/memory.jsonl", "--out", "results/runs/development_full_history.json"],
         "prerequisite": "Finish and resolve development memory review; run separately with each approved model configuration; keep separate output files"},
        {"stage": "final_extraction", "command": [sys.executable, "-m", "eval.run_extraction", "--data", "data/test/extraction.jsonl", "--out", "results/runs/final_extraction.json"], "prerequisite": "Reviewed test set, agreement checks, approved protocol and committed freeze manifest"},
        {"stage": "final_agent", "command": [sys.executable, "-m", "eval.run_agent", "--data", "data/test/agent.jsonl", "--out", "results/runs/final_agent.json"], "prerequisite": "Reviewed test set, agreement checks, approved protocol and committed freeze manifest"},
        {"stage": "final_memory", "command": [sys.executable, "-m", "eval.run_pilot", "--data", "data/test/memory.jsonl", "--out", "results/runs/final_memory.json"], "prerequisite": "Development comparison, authored and reviewed held-out memory scenarios, approved protocol and committed freeze manifest"},
    ]
    report = {"prepared_at": datetime.now(timezone.utc).isoformat(), "round_id": batch["round_id"], "members": members,
              "exact_input_reuse_candidates": candidates, "exact_input_reuse_candidate_count": len(candidates),
              "zaeem_flagged_reason_counts": dict(flagged_reasons), "accepted_development_memory": memory,
              "remaining_review_manifest": remaining, "prepared_experiment_commands": commands,
              "protocol_approved": bool(protocol.get("approved_by_students")),
              "memory_test_exists": (ROOT / "data/test/memory.jsonl").exists(), "test_freeze_exists": (ROOT / "data/freeze.json").exists(),
              "reviews_copied_or_generated": False, "member_names_changed": False, "model_runs_started": False,
              "meaning": "Preparation only. Similar question wording is not evidence of identical language, dates, rules, or context."}
    (ROOT / "results/next_evaluation_stage.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps({key: report[key] for key in ("members", "exact_input_reuse_candidate_count", "zaeem_flagged_reason_counts", "accepted_development_memory", "protocol_approved", "memory_test_exists", "test_freeze_exists", "reviews_copied_or_generated", "model_runs_started")}, indent=2))


if __name__ == "__main__":
    main()
