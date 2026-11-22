"""Collect actual failures, preserving raw expected and observed outputs for human grouping."""
import argparse
import json
from collections import Counter
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("results", nargs="+")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    failures = []
    for filename in args.results:
        result = json.loads(Path(filename).read_text(encoding="utf-8"))
        for row in result["rows"]:
            correct = row.get("success", row.get("correct", all(row.get("field_correct", {}).values())))
            if not correct or row.get("error"):
                failures.append({"result_file": filename, "item_id": row["id"], "language": row["language"],
                    "source": row.get("source"), "expected": row.get("gold"), "actual": row.get("predicted"),
                    "cause": "runtime_or_parse_failure" if row.get("error") else "needs_student_error_classification",
                    "raw_error": row.get("error"), "planned_fix": None})
    report = {"failures": failures, "failure_count": len(failures), "counts": dict(Counter(x["cause"] for x in failures)),
        "rubric_minimum_met": len(failures) >= 10,
        "note": "Students must group causes and write planned fixes without changing raw outputs. Never manufacture failures to meet the minimum."}
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Collected {len(failures)} real failed outputs")

if __name__ == "__main__":
    main()
