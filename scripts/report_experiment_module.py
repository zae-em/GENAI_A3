"""Verify and report one completed component experiment without repeating its predictions."""
import argparse
import csv
import io
import json
import subprocess
import sys
from datetime import datetime, timezone

from app.core.config import ROOT
from eval.common import read_jsonl, sha
from eval.run_reviewed import verify_freeze
from scripts.a4_scope import current_scope


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", choices=("extraction", "agent"))
    args = parser.parse_args()
    if current_scope()["results"] != "results/a4":
        raise ValueError("This module report requires the current two-reviewer subset")
    freeze = verify_freeze()
    raw = ROOT / "results/a4/reviewed_rows.jsonl"
    before = sha(raw)
    subprocess.run([sys.executable, "-m", "scripts.analyze_a4"], cwd=ROOT, check=True, capture_output=True)
    analysis = json.loads((ROOT / "results/a4/analysis.json").read_text(encoding="utf-8"))
    if sha(raw) != before or analysis["status"] != "complete_limited_comparison":
        raise ValueError("Raw observations changed or component capture is incomplete")
    component = args.module
    cases = read_jsonl(ROOT / f"data/available_eval/test/{component}.jsonl")
    rows = [r for r in read_jsonl(raw) if r["component"] == component]
    expected = len(cases)*len(freeze["config"][component+"_alternatives"])
    if len(rows) != expected:
        raise ValueError("Incomplete module observations")
    errors = json.loads((ROOT / "results/a4/errors.json").read_text(encoding="utf-8"))
    errors = [r for r in errors if r["component"] == component]
    result = {"checked_at": datetime.now(timezone.utc).isoformat(), "module": component,
              "status": "complete_existing_frozen_experiment_verified",
              "operation": "Authoritative rescoring of actual saved predictions; no new inference",
              "accepted_cases": len(cases), "observations": len(rows), "expected_observations": expected,
              "alternatives": freeze["config"][component+"_alternatives"],
              "raw_capture_sha256": before, "freeze_sha256": analysis["freeze_sha256"],
              "raw_observations_modified": False, "new_model_requests": 0,
              "reviewers": freeze["config"]["reviewers"],
              "summaries": [r for r in analysis["summaries"] if r["component"] == component],
              "contrasts": {k: v for k, v in analysis["paired_cluster_comparisons"].items() if k.startswith(component+"_")},
              "failed_observations": len(errors), "distinct_failed_cases": len({r["id"] for r in errors}),
              "limits": ["Smaller accepted subset with project-member review and selection bias",
                         "Disjoint case splits are not independent generation seeds",
                         "This component experiment does not measure conversation compaction"]}
    out = ROOT / f"results/a4_modules/{component}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8", newline="\n")
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    fields = ["variant", "language", "n", "primary_micro", "fold_mean", "fold_sd", "failure_rate"]
    writer.writerow(fields)
    writer.writerows([[r[k] for k in fields] for r in result["summaries"]])
    (out / "main_results.csv").write_text(buffer.getvalue(), encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in result.items() if k not in {"summaries", "contrasts"}}, indent=2))
    print(json.dumps([r for r in result["summaries"] if r["language"] == "all"], indent=2))


if __name__ == "__main__":
    main()
