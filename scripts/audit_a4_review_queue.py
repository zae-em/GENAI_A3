"""Check authored queue counts, versions, split separation and computed scope boundaries."""
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone

from app.memory.scope import instruction_status, resolve_scope
from app.models.schemas import Extraction
from app.review.records import item_hash, read_records, source_hash
from app.review.team import entries, write_progress
from scripts.sync_cloud_reviews import ROOT


def audit(root=ROOT):
    batch, items, groups = entries(root)
    errors = []
    source_splits = {}
    for _path, rows in groups.items():
        for row in rows:
            source = row.get("text", row.get("request"))
            if source:
                source_splits.setdefault(source, set()).add(row["split"])
            candidates = ([{"gold": row["gold"], "resolved_gold": row.get("resolved_gold"), "timestamp": row["timestamp"]}]
                          if row["component"] == "extraction" else
                          [{**g, "timestamp": row["history"][g["source_turn"]]["timestamp"]} for g in row["gold_items"]]
                          if row["component"] == "memory" else [])
            for candidate in candidates:
                key = Extraction.model_validate(candidate["gold"])
                if key.is_instruction:
                    start, end = resolve_scope(key.scope_type, key.scope_phrase, candidate["timestamp"])
                    expected = {"valid_from": start.isoformat(), "valid_until": end.isoformat() if end else None}
                    if candidate["resolved_gold"] != expected:
                        errors.append(row["id"]+": proposed time boundary differs from code")
            if row["component"] == "memory":
                gold = row["gold_items"]
                for i, probe in enumerate(row["probes"]):
                    if i in (0, 2, 3, 4, 5):
                        rule_index = 0 if i == 0 else 2 if i in (2, 3) else 3
                        fields = gold[rule_index]["resolved_gold"] | {"status": "active"}
                        expected = "no" if instruction_status(fields, probe["timestamp"]) == "active" else "yes"
                    elif i == 1:
                        expected = "yes"
                    elif i == 6:
                        expected = gold[5]["gold"]["value"]
                    else:
                        conditional = gold[6]["resolved_gold"] | {"status": "active"}
                        active = instruction_status(conditional, probe["timestamp"]) == "active"
                        condition_matches = i == 7
                        expected = "no" if active and condition_matches else "yes"
                    if probe["answer"] != expected:
                        errors.append(row["id"]+"/"+probe["id"]+": proposed answer differs from computed status")
    if any(len(splits) > 1 for splits in source_splits.values()):
        errors.append("The same short source text appears in development and test")
    cloud = json.loads((root / "cloud-review/app/data/review-batch.json").read_text(encoding="utf-8"))
    archives = {r["item"]["id"]: r["item"] for r in read_records(root / "data/review_archives/batch01_original_items.jsonl")}
    current = {row["id"]: row for _path, row, _ref in items}
    for case in cloud["cases"]:
        item = current[case["id"]]
        if case["source_sha256"] != item_hash(item):
            errors.append(case["id"]+": stale cloud draft")
        prior = archives.get(case["id"])
        if case.get("prior_answer_hashes") and (not prior or source_hash(item) != source_hash(prior)
                                                or case["prior_answer_hashes"] != [item_hash(prior)]):
            errors.append(case["id"]+": unsafe reuse of an earlier original answer")
        if any("answer" in probe for probe in case.get("probes", [])):
            errors.append(case["id"]+": public memory questions disclose a proposed key")
    preparation = json.loads((root / "results/a4_next_batch_preparation.json").read_text())
    progress = write_progress(root)
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "round_id": batch["round_id"],
              "cards_by_component": dict(Counter(row["component"] for _path, row, _ref in items)),
              "members": progress["members"], "test_counts": preparation["test_items"],
              "memory_test_present": (root / "data/test/memory.jsonl").exists(),
              "test_frozen": (root / "data/freeze.json").exists(), "errors": errors,
              "human_history_unchanged_since_preparation": all(hashlib.sha256((root / "data" / name).read_bytes()).hexdigest() == digest
                  for name, digest in preparation["human_record_hashes_unchanged"].items()),
              "meaning": "Structural and code checks only; these do not grant human acceptance or independent language validation"}
    (root / "results/a4_review_queue_audit.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    return report


if __name__ == "__main__":
    report = audit()
    print(json.dumps(report, indent=2))
    raise SystemExit(bool(report["errors"]))
