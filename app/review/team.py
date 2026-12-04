"""Team-only mobile batch helpers. Never infer a human answer or approval."""
import json
from datetime import datetime, timezone
from pathlib import Path

from app.review.records import IO_LOCK, item_hash, read_records
from app.review.workflow import MEMBERS, accepted_by, owns_blind, read_json

SHORT_NAMES = {"23i-0526": "Musa", "23i-0756": "Abdullah", "23i-0684": "Zaeem"}
ROUND = "a4-team-batch-01"


def current_records(root, filename, round_id):
    return [row for row in read_records(Path(root) / "data" / filename) if row.get("round_id") == round_id]


def entries(root):
    root = Path(root)
    batch = read_json(root / "data/team_review_batch.json", {})
    cache, result = {}, []
    for entry in batch.get("items", []):
        path = (root / entry["dataset"]).resolve()
        if not path.is_relative_to((root / "data").resolve()) or path.suffix != ".jsonl":
            raise ValueError("Invalid batch dataset path")
        if path not in cache:
            cache[path] = read_records(path)
        item = next(x for x in cache[path] if x["id"] == entry["item_id"])
        result.append((path, item, entry))
    return batch, result, cache


def state(root, member):
    batch, all_items, groups = entries(root)
    round_id = batch.get("round_id", ROUND)
    reviewer = MEMBERS[member]
    reviews = current_records(root, "reviews.jsonl", round_id)
    blind = current_records(root, "blind_labels.jsonl", round_id)
    assigned = [(path, item, ref) for path, item, ref in all_items if ref["member"] == member]
    accepted, flagged, waiting = [], [], []
    for entry in assigned:
        _path, item, _ref = entry
        # This batch collects each person's own labels before displaying a proposed key.
        verdicts = [row for row in reviews if row.get("item_id") == item["id"] and row.get("item_sha256") == item_hash(item)
                    and row.get("reviewer") == reviewer and row.get("role") == "student"]
        latest = max(verdicts, key=lambda row: datetime.fromisoformat(row["checked_at"]), default=None)
        if latest and accepted_by(item, [latest], "student", reviewer) and owns_blind(item, blind, "student", reviewer):
            accepted.append(entry)
        elif latest and not latest.get("accepted"):
            flagged.append(entry)
        else:
            waiting.append(entry)
    return {"batch": batch, "groups": groups, "assigned": assigned, "accepted": accepted,
            "flagged": flagged, "waiting": waiting, "blind": blind, "reviews": reviews}


def record_base(item, member, round_id, when):
    if member not in MEMBERS:
        raise ValueError("Unknown team member")
    return {"item_id": item["id"], "item_sha256": item_hash(item), "reviewer": MEMBERS[member],
            "role": "student", "round_id": round_id, "component": item["component"],
            "language": item["language"], "split": item["split"], "checked_at": when,
            "review_method": "student_team_mobile_options"}


def write_progress(root):
    root = Path(root)
    with IO_LOCK:
        report = {"updated_at": datetime.now(timezone.utc).isoformat(), "round_id": ROUND, "members": {},
                  "meaning": "Actual recorded answers and verdicts; no automatic acceptance or chat notification"}
        for member, short in SHORT_NAMES.items():
            current = state(root, member)
            report["members"][member] = {"name": short, "assigned": len(current["assigned"]),
                                         "accepted": len(current["accepted"]), "flagged": len(current["flagged"]),
                                         "awaiting_review": len(current["waiting"])}
        target = root / "results/team_review_progress.json"
        target.parent.mkdir(exist_ok=True)
        temporary = target.with_suffix(".tmp")
        temporary.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
        temporary.replace(target)
    return report
