"""Compute agreement from original independent labels; never infer missing human judgments."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from app.review.records import same_source
from eval.common import ROOT, read_jsonl
from eval.metrics import agreement


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", required=True, help="JSONL: item_id, language, component, student_labels, reader_labels, resolution")
    parser.add_argument("--out", required=True)
    parser.add_argument("--development", action="store_true", help="Use development-only blind labels; never mix splits")
    args = parser.parse_args()
    rows = read_jsonl(args.labels)
    wanted_split = "dev" if args.development else "test"
    rows = [row for row in rows if row.get("split", "test") == wanted_split]
    current = {item["id"]: item for path in (ROOT / "data" / wanted_split).glob("*.jsonl") for item in read_jsonl(path)}
    excluded = [row["item_id"] for row in rows if row["item_id"] not in current or not same_source(row, current[row["item_id"]])]
    current_rows = [row for row in rows if row["item_id"] in current and same_source(row, current[row["item_id"]])]
    rows = list({row["item_id"]: row for row in current_rows}.values())
    groups = defaultdict(list)
    unresolved = []
    for row in rows:
        for field in ["is_instruction", "scope_type"] if row["component"] == "extraction" else ["tool", "approval_needed"]:
            pair = (str(row["student_labels"][field]), str(row["reader_labels"][field]))
            groups[(row["component"], row["language"], field)].append(pair)
            if pair[0] != pair[1] and not row.get("resolution"):
                unresolved.append(row["item_id"])
    result = {"split": wanted_split, "groups": {"/".join(key): agreement([a for a, b in pairs], [b for a, b in pairs]) for key, pairs in groups.items()},
              "unresolved_item_ids": sorted(set(unresolved)), "original_labels_preserved": True,
              "excluded_superseded_or_unknown_item_ids": sorted(set(excluded))}
    Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
