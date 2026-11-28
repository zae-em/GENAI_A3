"""Summarize actual setup/development observations; never call them held-out AI scores."""
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from eval.metrics import latency

ROOT = Path(__file__).resolve().parents[1]


def main():
    observations, timings = [], {}
    sources = ["dev_smoke_qwen_initial.json", "dev_smoke_alif_missing_assets.json",
               "dev_smoke_alif_missing_template.json", "dev_smoke_alif.json"]
    for filename in sources:
        path = ROOT / "results" / filename
        if not path.exists():
            continue
        report = json.loads(path.read_text(encoding="utf-8"))
        for index, row in enumerate(report.get("rows", [])):
            if not row.get("error"):
                continue
            category = ("Missing local assets" if "missing_assets" in filename else
                        "Missing official chat template" if "missing_template" in filename else
                        "Structured extraction rejected")
            fix = {"Missing local assets": "Complete and verify the explicitly approved assets before registration.",
                   "Missing official chat template": "Use the documented explicit completion adapter; do not invent native support.",
                   "Structured extraction rejected": "Require all JSON fields and original copied phrases; clarify when validation still fails."}[category]
            observations.append({"evidence_file": "results/"+filename, "row_index": index,
                                 "stage": "setup" if "missing_" in filename else "development",
                                 "model": report.get("model"), "language": row.get("language"),
                                 "source": row.get("source"), "category": category, "actual_error": row["error"],
                                 "invalid_attempts": row.get("invalid_attempts", []), "fix_or_next_step": fix})
    for filename, category, fix in [
        ("workflow_check_initial.json", "One-off email misclassified as a standing rule", "Add the development contrast; rerun the actual workflow."),
        ("workflow_check_reminder_failure.json", "One-off reminder / duration-unit error", "Add the contrast and reject minute/hour phrases in day-based scopes.")]:
        path = ROOT / "results" / filename
        if path.exists():
            for error in json.loads(path.read_text(encoding="utf-8")).get("errors", []):
                observations.append({"evidence_file": "results/"+filename, "stage": "development",
                                     "category": category, "actual_error": error["message"], "fix_or_next_step": fix})
    for filename in ["dev_smoke_qwen.json", "dev_smoke_alif.json"]:
        report = json.loads((ROOT / "results" / filename).read_text(encoding="utf-8"))
        for purpose in {row["purpose"] for row in report["rows"]}:
            rows = [row for row in report["rows"] if row["purpose"] == purpose]
            timings[filename+"/"+purpose] = latency([row["latency_ms"] for row in rows]) | {
                "failed_calls": sum(bool(row.get("error")) for row in rows),
                "note": "Small development smoke sample; includes load/cache effects, not a controlled speed comparison."}
    workflow = json.loads((ROOT / "results/workflow_check.json").read_text(encoding="utf-8"))
    calls = workflow.get("model_calls", [])
    for purpose in {call["purpose"] for call in calls}:
        selected = [call for call in calls if call["purpose"] == purpose]
        timings["current_workflow/"+purpose] = latency([call["latency_ms"] for call in selected]) | {
            "input_tokens": sum(call["input_tokens"] for call in selected),
            "output_tokens": sum(call["output_tokens"] for call in selected),
            "incremental_local_model_api_fee_usd": 0,
            "total_economic_cost_per_request": None,
            "note": "Actual model calls on this CPU laptop; equipment, electricity and internet costs were not measured."}
    report = {"generated_at": datetime.now(timezone.utc).isoformat(), "scope": "Observed setup and development failures only",
              "failure_observations": len(observations), "groups": dict(Counter(row["category"] for row in observations)),
              "stage_counts": dict(Counter(row["stage"] for row in observations)),
              "observations": observations, "timings": timings, "held_out_accuracy": None,
              "limitation": "Repeated inputs across setup states are separate observations, not distinct held-out failure examples. This does not satisfy the pending held-out quality analysis or research pilot."}
    (ROOT / "results/development_analysis.json").write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: report[k] for k in ["failure_observations", "groups", "stage_counts", "held_out_accuracy"]}, indent=2))


if __name__ == "__main__":
    main()
