"""Audit real imported team responses without changing answers or accepting labels."""
import json
from collections import Counter
from datetime import datetime, timezone

from app.review.records import item_hash, read_records
from app.review.team import SHORT_NAMES, entries, state
from app.review.workflow import MEMBERS
from scripts.sync_cloud_reviews import ROOT


def main():
    batch, assigned, _ = entries(ROOT)
    report = {"generated_at": datetime.now(timezone.utc).isoformat(), "round_id": batch["round_id"],
              "members": {}, "flagged": [], "original_choice_differences": [], "datasets": {},
              "human_records_changed": False, "evaluation_run": False}
    for member, short in SHORT_NAMES.items():
        current = state(ROOT, member)
        report["members"][short] = {name: len(current[name]) for name in ("assigned", "accepted", "flagged", "waiting")}
        for path, item, _ in current["flagged"]:
            verdict = [r for r in current["reviews"] if r.get("item_id") == item["id"]
                       and r.get("item_sha256") == item_hash(item) and r.get("reviewer") == MEMBERS[member]][-1]
            report["flagged"].append({"id": item["id"], "member": short, "dataset": path.relative_to(ROOT).as_posix(),
                "reason": verdict["comment"], "source": item.get("text", item.get("request")),
                "ledger": item.get("ledger", []), "now": item.get("now", item.get("timestamp")), "proposed_key": item.get("gold", item.get("gold_items"))})
    originals = read_records(ROOT / "data/blind_labels.jsonl")
    for _path, item, ref in assigned:
        records = [r for r in originals if r.get("round_id") == batch["round_id"] and r.get("item_id") == item["id"]
                   and r.get("reviewer") == MEMBERS[ref["member"]]]
        if not records:
            continue
        row = records[-1]
        proposed = item.get("gold", {"probe_answers": {p["id"]: p["answer"] for p in item.get("probes", [])}})
        differences = {k: {"original": v, "proposed": proposed.get(k)} for k, v in row["labels"].items()
                       if v != proposed.get(k) and not (k == "scope_type" and not row["labels"].get("is_instruction", True))}
        if differences:
            report["original_choice_differences"].append({"id": item["id"], "member": SHORT_NAMES[ref["member"]],
                "differences": differences, "meaning": "Disagreement with a proposed key; not proof the student is wrong"})
    for split in ("dev", "test"):
        for path in sorted((ROOT / "data" / split).glob("*.jsonl")):
            rows = read_records(path)
            report["datasets"][path.relative_to(ROOT).as_posix()] = {"items": len(rows),
                "languages": dict(Counter(x["language"] for x in rows)), "probes": sum(len(x.get("probes", [])) for x in rows)}
    report["totals"] = {key: sum(member[key] for member in report["members"].values())
                        for key in ("assigned", "accepted", "flagged", "waiting")}
    (ROOT / "results/team_batch_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: report[k] for k in ("totals", "members", "flagged", "original_choice_differences", "datasets")}, indent=2))


if __name__ == "__main__":
    main()
