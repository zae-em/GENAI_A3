"""Prepare a small mobile batch from existing drafts without editing or accepting them."""
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from app.review.records import item_hash, read_records
from app.review.team import ROUND, SHORT_NAMES, write_progress
from app.review.workflow import MEMBERS, read_json, save_private_member_links

ROOT = Path(__file__).resolve().parents[1]


def main():
    target = ROOT / "data/team_review_batch.json"
    if target.exists():
        batch = read_json(target, {})
        if batch.get("round_id") != ROUND:
            raise SystemExit("Another batch exists; preserve its human work")
    else:
        sources = [("data/dev/extraction.jsonl", None), ("data/dev/agent.jsonl", None),
                   ("data/test/agent.jsonl", {str(i) for i in range(5)})]
        groups = {}
        for name, chosen in sources:
            for item in read_records(ROOT / name):
                if chosen is not None and item["id"].rsplit("-", 2)[1] not in chosen:
                    continue
                groups.setdefault(item["id"].rsplit("-", 1)[0], []).append((name, item))
        owners, result = list(SHORT_NAMES), []
        for group_index, (_identifier, group) in enumerate(sorted(groups.items())):
            for language_index, language in enumerate(("en", "ur", "ru")):
                dataset, item = next((name, item) for name, item in group if item["language"] == language)
                member = owners[(group_index+language_index) % len(owners)]
                result.append({"item_id": item["id"], "dataset": dataset, "member": member,
                               "language": language, "component": item["component"], "source_sha256": item_hash(item)})
        counts = Counter(row["member"] for row in result)
        assert len(set(counts.values())) == 1 and set(counts) == set(MEMBERS)
        batch = {"round_id": ROUND, "created_at": datetime.now(timezone.utc).isoformat(),
                 "purpose": "First student-label review batch; not the complete Assignment 4 evaluation dataset",
                 "method": "Three actual students only; no external or anonymous reader is claimed",
                 "items": result, "members": {member: {"name": MEMBERS[member], "short_name": short,
                             "assigned_items": counts[member]} for member, short in SHORT_NAMES.items()},
                 "dataset_splits_preserved": True, "human_reviews_created": False,
                 "instruction": "Choose your own labels first, then inspect the proposed key and accept, flag or mark unsure."}
        target.write_text(json.dumps(batch, indent=2)+"\n", encoding="utf-8", newline="\n")
    protocol_path = ROOT / "data/protocol.json"
    protocol = read_json(protocol_path, {})
    protocol["independent_reader"] = None
    protocol["label_review_mode"] = "student_team"
    protocol["label_review_members"] = list(MEMBERS.values())
    protocol["review_round"] = ROUND
    protocol["external_language_validation"] = False
    protocol["assignment"] = 4
    protocol["minimum_test_examples_per_component"] = 100
    protocol.setdefault("choice_provenance", {}).pop("reader_id_as_stated", None)
    protocol["choice_provenance"]["reader_correction"] = "User withdrew the earlier anonymous reader ID as randomly filled and requested the three named students only."
    protocol_path.write_text(json.dumps(protocol, indent=2)+"\n", encoding="utf-8", newline="\n")
    history_path = ROOT / "data/review_provenance_notes.json"
    if not history_path.exists():
        historical = read_records(ROOT / "data/reviews.jsonl")
        history = {"recorded_at": datetime.now(timezone.utc).isoformat(),
                   "reason": "User stated the earlier reader ID was randomly filled; no external language reviewer is confirmed.",
                   "new_round": ROUND, "original_records_preserved": True,
                   "prior_round_records_count_as_current_round": False,
                   "legacy_reader_rows": [{"item_id": row["item_id"], "record_sha256": hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest(),
                                           "status": "unverified historical entry; not evidence of an independent reader"}
                                          for row in historical if row.get("role") == "independent_reader"]}
        history_path.write_text(json.dumps(history, indent=2)+"\n", encoding="utf-8", newline="\n")
    sharing = ROOT / "private/review_links.json"
    if sharing.exists():
        save_private_member_links(ROOT, read_json(sharing, {}))
    write_progress(ROOT)
    print(json.dumps({"round_id": ROUND, "total_examples": len(batch["items"]), "members": batch["members"],
                      "human_records_created": False, "external_reader_claimed": False}, indent=2))


if __name__ == "__main__":
    main()
