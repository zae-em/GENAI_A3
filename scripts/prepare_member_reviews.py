"""Assign review work and produce private member links, never human judgments."""
import json
from datetime import datetime, timezone
from pathlib import Path

from app.review.workflow import MEMBERS, allocate, load_items, read_json, save_private_member_links

ROOT = Path(__file__).resolve().parents[1]


def main():
    items = load_items(ROOT)
    target = ROOT / "data/review_assignments.json"
    assignments, weights = allocate(items, read_json(target, {}).get("assignments", {}))
    report = {"generated_at": datetime.now(timezone.utc).isoformat(),
              "meaning": "Planned review allocation only; not a contribution claim or acceptance",
              "allocation_method": "Keep aligned translations together; balance each AI component, with checked-unit workload as the tiebreaker; preserve saved ownership",
              "assignments": assignments,
              "members": {member: {"name": name, "items": sum(assignments[x["id"]] == member for _, x in items),
                                   "review_units": weights[member]} for member, name in MEMBERS.items()}}
    target.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    private_path = ROOT / "private/review_links.json"
    if private_path.exists():
        save_private_member_links(ROOT, read_json(private_path, {}))
    print(json.dumps({"members": report["members"], "human_records_created": False,
                      "private_member_links_saved": private_path.exists()}, indent=2))


if __name__ == "__main__":
    main()
