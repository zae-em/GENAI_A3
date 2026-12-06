"""Describe saved development failures; never edit frozen inputs or issue a call."""
import json
import math
from collections import Counter
from datetime import datetime, timezone

from app.core.config import ROOT
from eval.common import sha
from eval.memory_gate import accepted_items, observations, selection
from eval.timed_probe import temporal_facts

if (ROOT / "data/memory_development_v4/study.json").exists():
    from eval.development_author_format import OUT, STUDY, verify
else:
    from eval.timed_development_cached import OUT, STUDY, verify


def main():
    verify()
    items = accepted_items()
    gate = selection(items, OUT)
    lookup = {item["id"]: item for item in items}
    groups, examples = {}, []
    for model in ("qwen", "alif"):
        rows = observations(items, model, OUT / f"dev_{model}_full_history.jsonl")
        for language in ("en", "ur", "ru"):
            selected = [row for row in rows if row["language"] == language]
            failed = [row for row in selected if not row["correct"]]
            metadata = []
            for row in failed:
                probe = next(p for p in lookup[row["item_id"]]["probes"] if p["id"] == row["probe_id"])
                metadata.append(probe["failure_type"])
            planned = gate["models"][model]["languages"][language]["expected_accepted_probes"]
            correct = sum(row["correct"] for row in selected)
            best = correct + planned-len(selected)
            required = math.ceil(gate["minimum_accuracy_per_language"]*planned)
            groups[model+"/"+language] = {"observed": len(selected), "failed": len(failed),
                "planned_total": planned, "correct_so_far": correct,
                "correct_needed_at_original_gate": required,
                "maximum_correct_even_if_all_remaining_succeed": best,
                "original_gate_still_mathematically_possible": best >= required,
                "runtime_errors": dict(Counter(row["error"] for row in failed if row["error"])),
                "failure_types_from_authored_reference_metadata": dict(Counter(metadata))}
        # One representative of each observed error pattern; fixed source order,
        # not a success-selected set or a newly accepted human error annotation.
        seen = set()
        for row in rows:
            if row["correct"]:
                continue
            item = lookup[row["item_id"]]
            probe = next(p for p in item["probes"] if p["id"] == row["probe_id"])
            pattern = (row["language"], row["probe_id"], row["error"])
            if pattern in seen:
                continue
            seen.add(pattern)
            examples.append({"model": model, "item_id": item["id"], "language": row["language"],
                "probe_id": probe["id"], "question": probe["question"], "reference": row["gold"],
                "predicted": row["predicted"], "error": row["error"],
                "failure_type_from_reference_metadata": probe["failure_type"],
                "code_time_periods": temporal_facts(item["history"], probe["timestamp"]),
                "relevant_authored_rules": [{"source_turn": entry["source_turn"],
                    "source": item["history"][entry["source_turn"]]["content"],
                    "source_time": item["history"][entry["source_turn"]]["timestamp"]}
                    for entry in item["gold_items"]]})
    result = {"checked_at": datetime.now(timezone.utc).isoformat(), "study_sha256": sha(STUDY),
              "stage": "development_only", "groups": groups, "examples": examples,
              "complete_matched_development": all(v["complete_matched_development"] for v in gate["models"].values()),
              "candidate_gate_impossible_from_observed_failures": {
                  model: gate["five_matched_scenarios_per_language"] and any(
                      not groups[model+"/"+lang]["original_gate_still_mathematically_possible"]
                      for lang in ("en", "ur", "ru")) for model in ("qwen", "alif")},
              "held_out_data_used": False, "model_calls_issued": 0, "human_error_labels_created": False,
              "interpretation": [
                  "Full-history failures cannot be attributed to compaction",
                  "The authored inflation label includes keeping a restriction after expiry or when its condition is false",
                  "Permission questions use consistency with the stated rules as their target, not authorization to execute an external action",
                  "A conservative refusal can disagree with that key; inspect this task assumption before calling the result a general reasoning failure",
                  "The best-case gate bound is arithmetic, not a final accuracy or a rule to stop the registered capture",
                  "Any prospective development revision needs a new registered version; completed outputs and held-out prompts stay unchanged"]}
    target = OUT / "development_error_audit.json"
    target.write_text(json.dumps(result, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    print(json.dumps({"groups": groups, "representative_examples": len(examples), "held_out_results": False}))


if __name__ == "__main__":
    main()
