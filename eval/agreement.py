"""Compute agreement from original independent labels; never infer missing human judgments."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from eval.common import read_jsonl
from eval.metrics import agreement


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", required=True, help="JSONL: item_id, language, component, student_labels, reader_labels, resolution")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    rows = read_jsonl(args.labels)
    groups = defaultdict(list)
    unresolved = []
    for row in rows:
        for field in ["is_instruction", "scope_type"] if row["component"] == "extraction" else ["tool", "approval_needed"]:
            pair = (str(row["student_labels"][field]), str(row["reader_labels"][field]))
            groups[(row["component"], row["language"], field)].append(pair)
            if pair[0] != pair[1] and not row.get("resolution"):
                unresolved.append(row["item_id"])
    result = {"groups": {"/".join(key): agreement([a for a, b in pairs], [b for a, b in pairs]) for key, pairs in groups.items()},
              "unresolved_item_ids": sorted(set(unresolved)), "original_labels_preserved": True}
    Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
