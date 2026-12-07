"""Refresh the portable teammate/agent state from actual local evidence."""
import json
import subprocess
from datetime import datetime, timezone

from app.core.config import ROOT
from eval.common import read_jsonl
from scripts.a4_scope import current_scope
from scripts.memory_module_paths import active_memory_module


def read(path, default=None):
    file = ROOT / path
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else default


def main():
    authorization = read("docs/authorizations.json", {})
    scope = current_scope()
    data_directory, results_directory = scope["dataset"], scope["results"]
    freeze = read(data_directory+"/freeze.json")
    analysis = read(results_directory+"/analysis.json", {})
    public = read("results/a4/public_demo.json", {})
    availability = read("results/a4/availability_check.json", {})
    verification = read("results/verification.json", {})
    policy = read("data/review_collection_policy.json", {})
    stop = read("results/a4_closeout/STOP_STATUS.json", {})
    resumed = authorization.get("finalization_resumed_on_main", False)
    final_reviews = read("results/a4_closeout/final_review_sync.json", {})
    module_study = read(active_memory_module()["study"], {})
    module = read((active_memory_module()["out"]+"/scored.json"), {}) or read((active_memory_module()["out"]+"/progress.json"), {})
    known_gaps = freeze["config"]["known_gaps"]
    if final_reviews.get("all_output_ratings_received"):
        known_gaps = [g for g in known_gaps if "No independent two-person generated-output ratings" not in g]
    memory_version = "v4" if (ROOT / "data/memory_development_v4/study.json").exists() else "v3"
    memory_results = f"results/a4_memory_{memory_version}"
    memory_study = f"data/memory_development_{memory_version}/study.json"
    timed_study = read(memory_study, {})
    development = read(memory_results+"/development_progress.json", {})
    development_snapshot = read(memory_results+"/paper_summary.json", {})
    retained = read("results/a4_retained_development/scored.json", {})
    retained_capture = read("results/a4_retained_development/analysis.json", {})
    if retained_capture.get("observations", 0) > retained.get("observations", 0):
        retained = retained_capture
    development_state = development.get("status", "corrected_study_registered" if timed_study else "not_started")
    if development_snapshot.get("rows") and any(r["observed_probes"] for r in development_snapshot["rows"]):
        development_state = ("completed_currently_accepted_development_only" if development_snapshot.get("all_currently_accepted_probes_completed")
                             else "capture_in_progress")
    final_scope = read("results/a4_closeout/final_scope_audit.json", {})
    if final_scope.get("status") == "closed_available_evidence":
        development_state = "historical_incomplete_capture_stopped_by_current_reviewer_scope"
        retained = {"status": "cancelled_before_inference_by_current_reviewer_scope", "observations": 0,
                    "expected_observations": retained.get("expected_observations")}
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
             "memory_development_status": development_state,
             "memory_development_observations": [{k: r[k] for k in ("model", "language", "observed_probes", "expected_accepted_probes")}
                                                 for r in development_snapshot.get("rows", [])],
             "memory_development_version": timed_study.get("version"),
             "memory_development_study": memory_study,
             "memory_development_results": memory_results,
             "retained_memory_development": {
                 "registration": "data/retained_development_v1/study.json",
                 "results": "results/a4_retained_development",
                 "status": retained.get("status", "registered_waiting"),
                 "observations": retained.get("observations", 0),
                 "expected_observations": retained.get("expected_observations"),
                 "held_out_evidence": False, "original_gate_waived": False},
             "sequential_module_experiments": {
                 "extraction": read("results/a4_modules/extraction/report.json", {}).get("status", "not_reported"),
                 "agent": read("results/a4_modules/agent/report.json", {}).get("status", "not_reported"),
                 "memory": {"registration": active_memory_module()["study"] if module_study else None,
                            "status": module.get("status", "registered" if module_study else "not_registered"),
                            "observations": module.get("observations", 0), "expected_observations": module.get("expected_observations"),
                            "languages": module_study.get("languages", []), "held_out_results": False}},
             "legacy_memory_scores_used_for_selection": False,
             "legacy_memory_audit": "results/a4_closeout/memory_time_context_audit.json",
             "final_review_status": {key: final_reviews.get(key) for key in (
                 "accepted_dev_items", "protocol_decisions_received", "paired_output_count", "all_output_ratings_received", "all_assigned_cards_submitted")},
             "accepted_memory_development_by_language": {
                 lang: (final_scope.get("original_accepted_development_by_language", {}).get(lang, 0)
                        + final_scope.get("separate_actual_final_acceptances_by_language", {}).get(lang, 0))
                 if final_scope else next((r["accepted_scenarios"] for r in development_snapshot.get("rows", [])
                                          if r["language"] == lang), 0) for lang in ("en", "ur", "ru")},
             "candidate_observations_are_historical_only": bool(final_scope),
             "analysis_observations": analysis.get("observations"), "local_product_url": "http://127.0.0.1:8502",
             "public_product_url": public.get("url"), "public_link_is_temporary": True,
             "latest_passive_health": {k: availability.get(k) for k in ("checked_at", "http_reachable")},
             "public_access_code_in_repository": False, "public_access_instruction": "Ask Zaeem privately for the demo access code",
             "local_engineering_test_result": {k: verification.get(k) for k in ("checked_at", "passed", "failed", "all_checks_passed")},
             "known_gaps": known_gaps, "full_original_study_complete": False,
             "original_research_plan_confirmed_historically": final_reviews.get("both_confirm_original_plan", False),
             "original_full_study_currently_approved": scope.get("full_original_study_approved", False),
             "final_scope_audit": "results/a4_closeout/final_scope_audit.json" if final_scope else None,
             "confirmed_plan": "data/final_closeout/protocol_confirmed.json" if final_reviews.get("both_confirm_original_plan") else None,
             "next_agent_reads": ["AGENTS.md", "knowledge/README.md", "knowledge/HANDOFF.md", "docs/A4_REPRODUCIBILITY.md"],
             "private_local_state_excluded": [".env", "private/", "runtime/", "models/"],
             "warning": "A snapshot is not a standing monitor. Verify current files and live deployment before making claims."}
    (ROOT / "knowledge/STATE.json").write_text(json.dumps(state, indent=2)+"\n", encoding="utf-8")
    access = "# Team access\n\nRepository: https://github.com/zae-em/GENAI_A3\n\nLatest work branch: `"+branch+"`.\n\nLocal product: http://127.0.0.1:8502\n\n"
    if public.get("url"):
        access += "Last issued product address: "+public["url"]+"\n\nEnter the private demo access code supplied by Zaeem. The code is not in GitHub.\n\n"
        access += ("Latest passive connectivity check passed.\n\n" if availability.get("http_reachable") else
                   "Latest passive connectivity check failed. Use the local product while the public link is unavailable.\n\n")
        access += "Evidence: `results/a4/availability_check.json`. Earlier browser verification is historical and does not verify a replacement hostname.\n\n"
    else:
        access += "Published product link is being prepared. The cloud review form is not the product.\n\n"
    access += "The temporary product link needs the host laptop and connector to stay running; it can change on restart. "
    access += "Use only fictional details in the shared demo. Your review-form links are a separate service.\n\n"
    access += "For another laptop or agent, start at [the knowledge base](../knowledge/README.md). "
    access += "Clone the indicated branch, create your own local configuration, and read the model-download permission requirements.\n"
    (ROOT / "docs/TEAM_ACCESS.md").write_text(access, encoding="utf-8")
    progress = read("results/team_review_progress.json", {})
    review_text = ["# What the review records establish", "",
                   "The final analysis uses the preserved Zaeem/Musa freeze. "
                   "Abdullah's authentic submissions and the expanded analysis remain historical, following the latest owner instruction.", "",
                   "| Member | Assigned | Accepted | Flagged | Awaiting |", "|---|---:|---:|---:|---:|"]
    for member in progress.get("members", {}).values():
        review_text.append(f"| {member['name']} | {member['assigned']} | {member['accepted']} | {member['flagged']} | {member['awaiting_review']} |")
    review_text += ["", "These are checks of authored examples and proposed reference answers. "
                    "A submitted issue remains flagged. It is not an accepted reference, and it is not a model failure.", "",
                    "The separate final form asks people to rate the same actual AI drafts, check the remaining development stories, "
                    "and choose the research plan. Existing answers on different examples cannot replace this evidence.", "",
                    f"Paired outputs currently received: {final_reviews.get('paired_output_count', 0)}. "
                    f"Final development acceptances received: {final_reviews.get('accepted_dev_items', 0)}. "
                    f"Research-plan decisions received: {final_reviews.get('protocol_decisions_received', 0)}.", "",
                    "The owner keeps personal final-review links in `private/Final_Review_Links.txt`. "
                    "The keys stay outside GitHub. Choose your own answers; do not copy another member's ratings.", "",
                    "Sources: `results/team_review_progress.json`, `results/a4_closeout/final_review_sync.json`, "
                    "and the two versioned dataset freezes. Run `python -m scripts.update_knowledge` to refresh this page.", ""]
    if final_reviews.get("all_assigned_cards_submitted"):
        review_text += ["The final round is now complete. Both reviewers' actual output ratings, the remaining development "
                        "acceptances and the original-plan decisions are saved. No resubmission of these cards is needed. "
                        "See `results/a4_closeout/human_evaluation.json` for agreement and rating distributions.", ""]
    (ROOT / "knowledge/REVIEW_STATUS.md").write_text("\n".join(review_text), encoding="utf-8", newline="\n")
    print(json.dumps({"branch": branch, "observations": len(rows), "expected": expected,
                      "public_product_url": public.get("url"), "knowledge_base_written": True}))


if __name__ == "__main__":
    main()
