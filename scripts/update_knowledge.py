"""Refresh the portable teammate/agent state from actual local evidence."""
import json
import subprocess
from datetime import datetime, timezone

from app.core.config import ROOT
from eval.common import read_jsonl


def read(path, default=None):
    file = ROOT / path
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else default


def main():
    authorization = read("docs/authorizations.json", {})
    expanded = authorization.get("include_abdullah_actual_reviews", {}).get("approved", False)
    data_directory = "data/available_eval_v2" if expanded else "data/available_eval"
    results_directory = "results/a4_expanded" if expanded else "results/a4"
    freeze = read(data_directory+"/freeze.json")
    analysis = read(results_directory+"/analysis.json", {})
    public = read("results/a4/public_demo.json", {})
    verification = read("results/verification.json", {})
    policy = read("data/review_collection_policy.json", {})
    stop = read("results/a4_closeout/STOP_STATUS.json", {})
    resumed = authorization.get("finalization_resumed_on_main", False)
    final_reviews = read("results/a4_closeout/final_review_sync.json", {})
    timed_study = read("data/memory_development_v3/study.json", {})
    development = read("results/a4_memory_v3/development_progress.json", {})
    rows_path = ROOT / results_directory / "reviewed_rows.jsonl"
    rows = read_jsonl(rows_path) if rows_path.exists() else []
    branch = subprocess.check_output(["git", "branch", "--show-current"], cwd=ROOT, text=True).strip()
    expected = sum(value*len(freeze["config"][f"{key.split('/')[0]}_alternatives"])
                   for key, value in freeze["counts"].items() if "/test/" in key)
    state = {"generated_at": datetime.now(timezone.utc).isoformat(), "project": "Anchor", "assignment": "AI-4009 Assignment 4",
             "work_state": "finalization_resumed" if resumed else stop.get("status", "active"), "handoff_file": stop.get("handoff"),
             "track": "R&D Product", "branch": branch, "repository": "https://github.com/zae-em/GENAI_A3",
             "actual_reviewers_used": freeze["config"]["reviewers"], "excluded_reviewer_ids": freeze["config"]["excluded_reviewer_ids"],
             "review_collection_closed": not policy.get("additional_review_rounds_allowed", False),
             "current_review_scope": policy.get("reopened_scope", "Original collection closed"),
             "accepted_item_counts": freeze["counts"],
             "checkpoint_observations": len(rows), "expected_observations": expected,
             "active_dataset": data_directory, "active_results": results_directory,
             "active_component_inference_complete": analysis.get("status") == "complete_limited_comparison",
             "original_component_inference_complete": read("results/a4/analysis.json", {}).get("status") == "complete_limited_comparison",
             "analysis_status": analysis.get("status", "not_generated"),
             "memory_development_status": development.get("status", "corrected_study_registered" if timed_study else "not_started"),
             "memory_development_version": timed_study.get("version"),
             "legacy_memory_scores_used_for_selection": False,
             "legacy_memory_audit": "results/a4_closeout/memory_time_context_audit.json",
             "final_review_status": {key: final_reviews.get(key) for key in (
                 "accepted_dev_items", "protocol_decisions_received", "paired_output_count", "all_output_ratings_received")},
             "analysis_observations": analysis.get("observations"), "local_product_url": "http://127.0.0.1:8502",
             "public_product_url": public.get("url"), "public_link_is_temporary": True,
             "public_access_code_in_repository": False, "public_access_instruction": "Ask Zaeem privately for the demo access code",
             "local_engineering_test_result": {k: verification.get(k) for k in ("checked_at", "passed", "failed", "all_checks_passed")},
             "known_gaps": freeze["config"]["known_gaps"], "full_original_study_complete": False,
             "next_agent_reads": ["AGENTS.md", "knowledge/README.md", "knowledge/HANDOFF.md", "docs/A4_REPRODUCIBILITY.md"],
             "private_local_state_excluded": [".env", "private/", "runtime/", "models/"],
             "warning": "A snapshot is not a standing monitor. Verify current files and live deployment before making claims."}
    (ROOT / "knowledge/STATE.json").write_text(json.dumps(state, indent=2)+"\n", encoding="utf-8")
    access = "# Team access\n\nRepository: https://github.com/zae-em/GENAI_A3\n\nLatest work branch: `"+branch+"`.\n\nLocal product: http://127.0.0.1:8502\n\n"
    if public.get("url"):
        access += "Published product: "+public["url"]+"\n\nEnter the private demo access code supplied by Zaeem. The code is not in GitHub.\n\n"
    else:
        access += "Published product link is being prepared. The cloud review form is not the product.\n\n"
    access += "The temporary product link needs the host laptop and connector to stay running; it can change on restart. "
    access += "Use only fictional details in the shared demo. Your review-form links are a separate service.\n\n"
    access += "For another laptop or agent, start at [the knowledge base](../knowledge/README.md). "
    access += "Clone the indicated branch, create your own local configuration, and read the model-download permission requirements.\n"
    (ROOT / "docs/TEAM_ACCESS.md").write_text(access, encoding="utf-8")
    print(json.dumps({"branch": branch, "observations": len(rows), "expected": expected,
                      "public_product_url": public.get("url"), "knowledge_base_written": True}))


if __name__ == "__main__":
    main()
