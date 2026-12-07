"""Audit the final two-reviewer scope and preserve cancelled historical evidence."""
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone

from app.core.config import ROOT
from eval.common import read_jsonl
from eval.run_reviewed import verify_freeze
from scripts.a4_scope import current_scope


def main():
    scope = current_scope()
    verify_freeze()
    directory = ROOT / scope["dataset"]
    freeze = json.loads((directory / "freeze.json").read_text(encoding="utf-8"))
    if freeze["config"]["reviewers"] != ["Muhammad Zaeem", "Muhammad Musa Khan"]:
        raise ValueError("Final component cohort differs from the latest owner instruction")
    analysis = json.loads((ROOT / scope["results"] / "analysis.json").read_text(encoding="utf-8"))
    if analysis["status"] != "complete_limited_comparison":
        raise ValueError("Final component evidence is incomplete")
    accepted_agent_ids = {row["id"] for row in read_jsonl(directory / "test/agent.jsonl")}
    human = json.loads((ROOT / "results/a4_closeout/final_review_sync.json").read_text(encoding="utf-8"))
    development = read_jsonl(directory / "dev/memory.jsonl")
    additions = read_jsonl(ROOT / "data/final_closeout/accepted_dev.jsonl")
    evidence = json.loads((ROOT / "data/final_closeout/accepted_dev_evidence.json").read_text(encoding="utf-8"))["items"]
    allowed = set(scope["reviewer_ids"])
    if any(row["observation_id"] not in accepted_agent_ids or set(row["ratings"]) != allowed
           for row in human["paired_outputs"]):
        raise ValueError("Human output sample or raters fall outside the final permitted subset")
    additions = [row for row in additions if evidence[row["id"]]["member_id"] in allowed]
    original_ids = {row["id"] for row in development}
    historical = read_jsonl(ROOT / "data/available_eval_v2/dev/memory.jsonl")
    excluded_ids = {row["id"] for row in historical} - original_ids
    output = ROOT / "results/a4_retained_development/observations.jsonl"
    if output.exists() and read_jsonl(output):
        raise ValueError("Unexpected retained-calibration observations need an explicit scope audit")
    captures = {}
    for name in ("qwen", "alif"):
        path = ROOT / f"results/a4_memory_v4/dev_{name}_full_history.jsonl"
        rows = read_jsonl(path)
        captures[name] = {"observations_preserved": len(rows),
                          "sha256_canonical_lf": hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
                          "original_laptop_file_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                          "excluded_source_observations": sum(row["item_id"] in excluded_ids for row in rows),
                          "incomplete": True, "used_for_final_model_selection": False}
    result = {"recorded_at": datetime.now(timezone.utc).isoformat(), "status": "closed_available_evidence",
              "authority": "Latest owner-supplied AGENTS.md: use only Zaeem and Musa; exclude Abdullah's reviews from this analysis; human collection closed",
              "analysis_source": scope["results"], "dataset_source": scope["dataset"],
              "reviewer_ids": sorted(allowed), "excluded_reviewer_ids": ["23i-0756"],
              "component_observations": analysis["observations"], "component_freeze_sha256": analysis["freeze_sha256"],
              "paired_human_outputs": len(human["paired_outputs"]),
              "paired_human_output_sources_within_final_subset": True,
              "paired_human_rater_ids_within_current_scope": True,
              "original_accepted_development_by_language": dict(Counter(row["language"] for row in development)),
              "separate_actual_final_acceptances_by_language": dict(Counter(row["language"] for row in additions)),
              "excluded_historical_memory_item_ids": sorted(excluded_ids),
              "historical_development_capture_stopped": True, "historical_captures": captures,
              "retained_calibration_model_observations": 0,
              "retained_calibration_status": "not_started; queued capture cancelled because its matched Roman Urdu story requires an excluded review",
              "original_held_out_memory_study_complete": False, "original_full_study_authorized_by_current_scope": False,
              "historical_plan_decisions_preserved": "data/final_closeout/protocol_confirmed.json",
              "new_human_collection_allowed": False, "raw_observations_modified": False,
              "registered_group_changed": False,
              "interpretation": "The final component analysis uses the existing two-reviewer freeze. Historical expanded results, actual final ratings, registrations and incomplete candidate captures remain preserved. No cancelled study is represented as a completed result, and no original memory-study gate is waived."}
    (ROOT / "results/a4_closeout/final_scope_audit.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
