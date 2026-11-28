"""Record real final-run prerequisites and the freeze gate's actual response.

This is a readiness audit, never a substitute for held-out model results or human checks.
"""
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from app.review.records import item_hash
from eval.common import check_reviews, read_jsonl

ROOT = Path(__file__).resolve().parents[1]


def main():
    protocol = json.loads((ROOT / "data/protocol.json").read_text(encoding="utf-8"))
    reviews = read_jsonl(ROOT / "data/reviews.jsonl") if (ROOT / "data/reviews.jsonl").exists() else []
    files, errors = {}, {}
    for split in ("dev", "test"):
        items = [item for path in sorted((ROOT / "data" / split).glob("*.jsonl")) for item in read_jsonl(path)]
        errors[split] = check_reviews(items, reviews, protocol)
        for component in ("extraction", "agent", "memory"):
            group = [item for item in items if item["component"] == component]
            accepted = sum(any(r.get("item_id") == item["id"] and r.get("item_sha256") == item_hash(item)
                               and r.get("accepted") and r.get("role") == "student" and r.get("reviewer")
                               and set(item.get("review_units", [item["id"]])).issubset(set(r.get("checked_units", [])))
                               for r in reviews) for item in group)
            files[f"{split}/{component}"] = dict(items=len(group), current_student_accepted_items=accepted,
                languages={lang: sum(item["language"] == lang for item in group) for lang in protocol["languages"]})
    # Run the actual existing gate. It refuses incomplete human checks without making any model call.
    command = [sys.executable, "scripts/freeze_data.py"]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    protected_reviews = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                         for name in ("data/reviews.jsonl", "data/blind_labels.jsonl", "data/double_labels.jsonl")
                         if (ROOT / name).exists()}
    report = dict(checked_at=datetime.now(timezone.utc).isoformat(), datasets=files,
        actual_review_rows=len(reviews), human_review_error_counts={split: len(value) for split, value in errors.items()},
        review_errors=errors, review_record_hashes=protected_reviews,
        protocol_approved_by_students=protocol.get("approved_by_students", False),
        smallest_worthwhile_difference=protocol.get("smallest_worthwhile_difference"),
        agreed_independent_reader=protocol.get("independent_reader"),
        recorded_independent_ids=sorted({r["reviewer"] for r in reviews if r.get("role") == "independent_reader"}),
        double_labels_present=(ROOT / "data/double_labels.jsonl").exists(),
        final_freeze_present=(ROOT / "data/freeze.json").exists(),
        freeze_gate=dict(command=["python", "scripts/freeze_data.py"], exit_code=result.returncode,
                         stdout=result.stdout, stderr=result.stderr),
        final_model_runs_started=False, final_scores_produced=False,
        status="freeze_gate_passed_commit_manifest_before_model_runs" if result.returncode == 0 else "blocked_by_incomplete_prerequisites")
    (ROOT / "results/final_evaluation_gate.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    lines = ["FINAL EVALUATION READINESS - SCRIPT-GENERATED", "",
             "Status: " + report["status"],
             "No final model scores were produced by this audit.",
             "The review forms save ONE item acceptance at a time, not a whole dataset.", ""]
    for name, group in files.items():
        lines.append(f"{name}: {group['current_student_accepted_items']} current student-accepted / {group['items']} authored items")
    lines += ["", "Use Student Data Review for each item; Urdu/Roman Urdu also need the agreed independent reader.",
              "Keep original blind labels for the selected sample and resolve actual disagreements.",
              "An internet dataset cannot replace these project-specific human records.",
              "Research memory test scenarios remain subject to the two-model development gate.",
              "The student-selected difference and reader ID do not approve other protocol fields or item labels.",
              "", "Actual freeze gate response:", result.stdout.strip(), result.stderr.strip()]
    (ROOT / "submission/REVIEW_STATUS.txt").write_text("\n".join(lines)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps({key: report[key] for key in ("status", "datasets", "human_review_error_counts",
        "protocol_approved_by_students", "agreed_independent_reader", "recorded_independent_ids", "freeze_gate",
        "final_model_runs_started", "final_scores_produced")}, indent=2))
    raise SystemExit(0 if result.returncode == 0 else 2)


if __name__ == "__main__":
    main()
