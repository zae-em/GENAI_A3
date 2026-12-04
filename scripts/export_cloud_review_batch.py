"""Copy only authored fictional cases into the cloud application's server-side data.

Does not publish, generate access keys, copy human reviews or accept labels.
"""
import json
from collections import Counter
from pathlib import Path

from app.memory.scope import instruction_status
from app.review.records import item_hash
from app.review.team import SHORT_NAMES, entries
from app.review.workflow import MEMBERS

ROOT = Path(__file__).resolve().parents[1]


def main():
    batch, items, groups = entries(ROOT)
    cases = []
    for path, item, ref in items:
        if not item.get("fictional") or item["component"] not in {"extraction", "agent"}:
            raise SystemExit("Only authored fictional extraction/agent cases may be exported")
        english = next(x for x in groups[path] if x["id"] == item["id"].rsplit("-", 1)[0]+"-en")
        cases.append({"id": item["id"], "member": ref["member"], "component": item["component"],
                      "language": item["language"], "split": item["split"], "source_sha256": item_hash(item),
                      "source": item.get("text", item.get("request")), "english": english.get("text", english.get("request")),
                      "now": item.get("timestamp", item.get("now")),
                      "ledger": [rule | {"effective_status": instruction_status(rule, item["now"])} for rule in item.get("ledger", [])],
                      "gold": item["gold"], "resolved_gold": item.get("resolved_gold"),
                      "review_units": item.get("review_units", [item["id"]])})
    output = ROOT / "cloud-review/app/data/review-batch.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    export = {"round_id": batch["round_id"], "title": "Anchor student review batch",
              "members": {member: {"name": MEMBERS[member], "short_name": short} for member, short in SHORT_NAMES.items()},
              "cases": cases, "scope": "First review batch, not the complete Assignment 4 study"}
    output.write_text(json.dumps(export, indent=2, ensure_ascii=False)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps({"server_side_export": str(output), "cases_per_member": dict(Counter(case["member"] for case in cases)),
                      "human_records_exported": False, "credentials_created": False, "published": False}, indent=2))


if __name__ == "__main__":
    main()
