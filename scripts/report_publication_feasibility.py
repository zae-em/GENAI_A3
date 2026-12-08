"""Report measured setup evidence without claiming an unfinished experiment succeeded."""

import json

from research.pilot_v1.runtime import ROOT


def main():
    folder = ROOT / "publication/pilot_v1"
    data = json.loads((folder / "data_audit.json").read_text())
    protocol = json.loads((folder / "registration.json").read_text())
    calls = [json.loads(line) for line in
             (ROOT / "results/publication/pilot_v1/runtime_smoke/calls.jsonl").read_text().splitlines()]
    report = {"data_case_count": data["case_count"], "existing_probe_count": data["probe_count"],
              "existing_labels_passed_author_oracle": data["existing_labels_recomputed_with_upstream_oracle"],
              "runtime_smoke_calls": len(calls), "measurements": [],
              "planned_writer_calls": protocol["planned_writer_calls"],
              "planned_memory_decisions": protocol["planned_memory_decisions"],
              "planned_control_decisions": protocol["planned_control_decisions"],
              "gpu_comparison_complete": False,
              "dataset_use_verdict": "Suitable for a development pilot; original permission labels verified by code",
              "publication_verdict": "Pending actual memory-comparison results and their novelty/limitations review",
              "computer_control_status": "Both browser and native computer tools failed to initialize: failed to write kernel assets; system cannot find the path specified",
              "cloud_execution": "Not started; requires owner-approved cloud-location assets and access/manual notebook launch"}
    for row in calls:
        response = row.get("response") or {}
        seconds = response.get("prompt_eval_duration", 0)/1e9
        report["measurements"].append({"call_id": row["call_id"], "wall_seconds": row["elapsed_seconds"],
                                       "prefill_tokens_per_second": response.get("prompt_eval_count", 0)/seconds
                                       if seconds else None,
                                       "input_tokens": response.get("prompt_eval_count"),
                                       "output_tokens": response.get("eval_count"), "error": row["error"]})
    (folder / "feasibility.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
