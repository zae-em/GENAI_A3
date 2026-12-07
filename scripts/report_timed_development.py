"""Generate a bounded development table without treating it as held-out memory evidence."""
import argparse
import json
from datetime import datetime, timezone

from app.core.config import ROOT
from eval.common import read_jsonl, sha
from eval.memory_gate import accepted_items, selection
from scripts.a4_scope import closed_historical_development

if (ROOT / "data/memory_development_v4/study.json").exists():
    from eval.development_author_format import OUT, STUDY, verify
else:
    from eval.timed_development_cached import OUT, STUDY, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-available-complete", action="store_true")
    args = parser.parse_args()
    study = verify()
    for path in OUT.glob("dev_*_full_history.jsonl"):
        if any(row.get("study_sha256") != sha(STUDY) or row.get("context_version") != "timed_v2"
               for row in read_jsonl(path)):
            raise ValueError("Development table would mix incompatible context versions")
    progress = selection(accepted_items(), OUT)
    rows = [{"model": model, "language": language, **values}
            for model, result in progress["models"].items()
            for language, values in result["languages"].items()]
    complete = all(row["observed_probes"] == row["expected_accepted_probes"] for row in rows)
    closed = closed_historical_development()
    if args.require_available_complete and not complete:
        raise SystemExit("Accepted development probes are still running; no final development table emitted")
    result = {"generated_at": datetime.now(timezone.utc).isoformat(),
              "study_sha256": sha(STUDY), "version": study["version"],
              "all_currently_accepted_probes_completed": complete,
              "matched_development_gate_complete": progress["five_matched_scenarios_per_language"] and complete,
              "selected_model": progress["selected_model"], "held_out_memory_results": False,
              "minimum_accuracy_per_language": progress["minimum_accuracy_per_language"],
              "rows": rows,
              "legacy_scores_used_for_selection": False}
    if closed:
        result.update(status="historical_capture_stopped_by_current_reviewer_scope",
                      used_in_final_analysis=False, selected_model=None,
                      closure_evidence="results/a4_closeout/final_scope_audit.json")
    OUT.mkdir(exist_ok=True)
    (OUT / "paper_summary.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8", newline="\n")
    end_row = chr(92) * 2
    tex = ["\\begin{table}[t]", "\\centering",
           "\\caption{Clock-corrected full-history development probes only. The denominator contains accepted development versions, not held-out conversations.}",
           "\\begin{tabular}{llrrr}", "\\toprule",
           "Model & Language & Stories & Probes & Exact (\\%) "+end_row, "\\midrule"]
    for row in rows:
        accuracy = "--" if row["observed_accuracy"] is None else f"{100*row['observed_accuracy']:.2f}"
        tex.append(f"{row['model'].capitalize()} & {row['language']} & {row['accepted_scenarios']} & "
                   f"{row['observed_probes']}/{row['expected_accepted_probes']} & {accuracy} "+end_row)
    tex += ["\\bottomrule", "\\end{tabular}", "\\end{table}",
            "This development version includes source clocks and code-resolved literal day periods. "
            "It uses the registered time and question layout with documented model-specific serialization. "
            "Its context capacity and timeout differ from the historical capture. "
            "The table therefore cannot isolate a causal effect of clock wording."]
    if not progress["five_matched_scenarios_per_language"]:
        tex.append("Missing accepted Urdu versions prevent the original matched per-language model gate. "
                   "No held-out memory study or complete model selection is claimed.")
    if complete and progress["five_matched_scenarios_per_language"]:
        gate = 100*progress["minimum_accuracy_per_language"]
        if not any(candidate["eligible"] for candidate in progress["models"].values()):
            tex.append(f"Neither candidate meets the predeclared {gate:.0f}\\% accuracy gate in every language. "
                       "No pilot model is selected. This project planning gate is distinct from the official marking rubric. "
                       "The separate retained-clock calibration uses the existing production candidate on accepted development data; it does not waive this gate.")
        elif progress["selected_model"] is None:
            tex.append("The gate has no unique selected candidate. No automatic pilot choice is claimed.")
    if not complete:
        tex = ["A separate clock-corrected development comparison is registered and still running. "
               "Its partial scores are withheld from this component report. "
               + ("The matched development versions now have accepted checks; both candidate captures must finish before model selection. "
                  if progress["five_matched_scenarios_per_language"] else
                  "Some Urdu development versions still lack accepted checks, preventing the original matched model gate. ") +
               "The current correction uses Alif's author-linked input envelope; unchanged Qwen observations retain explicit reuse provenance. "
               "The registered source, available coverage and append-only observations are included separately. "
               "This ongoing development capture is not held-out conversation-memory evidence."]
    target = ROOT / "submission/a4/paper/generated_memory"
    if closed:
        tex = ["The timed candidate capture remains an incomplete historical record. "
               "The final analysis excludes Abdullah's reviews under the owner's latest two-reviewer instruction; "
               "the matched Roman Urdu development versions depend on those excluded reviews. "
               "The capture and queued compaction calibration were therefore stopped, with every completed observation preserved. "
               "No model is selected as passing the original development gate and no held-out memory result is claimed. "
               "A Windows battery-triggered low-power interruption also affected a historical request; "
               "its raw prediction and wall-clock timing are retained in the audit, outside the completed component comparison."]
    target.mkdir(parents=True, exist_ok=True)
    (target / "development.tex").write_text("\n".join(tex)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
