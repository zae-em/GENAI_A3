"""Report actual paired judgments and derive plan approval from verified human events."""
import json
from collections import Counter
from datetime import datetime

from app.core.config import ROOT
from eval.common import sha
from scripts.sync_final_reviews import CRITERIA, MEMBERS, analyze, check_batch, read_json


def main():
    directory = ROOT / "results/a4_closeout"
    events = directory / "final_review_events.json"
    _, _, review = analyze(check_batch(ROOT), read_json(events))
    if json.loads(json.dumps(review)) != read_json(directory / "final_review_sync.json") or not review["all_assigned_cards_submitted"]:
        raise SystemExit("Complete source-matching original human events are required")
    paired = review["paired_outputs"]
    counts = {criterion: {member: dict(sorted(Counter(row["ratings"][member]["data"][criterion] for row in paired).items()))
                          for member in MEMBERS} for criterion in CRITERIA}
    result = {"recorded_export_at": review["exported_at"], "source_export_sha256": sha(events),
              "reviewers": MEMBERS, "outputs": len(paired), "rating_records": sum(len(row["ratings"]) for row in paired),
              "languages": dict(Counter(row["language"] for row in paired)),
              "unique_source_items": len({row["observation_id"] for row in paired}),
              "rating_counts": counts, "agreement": review["agreement_by_criterion"],
              "selection": "Fixed hash selection of two captured email drafts per language before ratings; condition labels hidden",
              "limits": ["Small selected sample of email drafts, not general generated text",
                         "Same source cases or translated scenarios can recur across outputs",
                         "Project members provided the ratings; ordinal groundedness is not a general factual hallucination rate"]}
    (directory / "human_evaluation.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8", newline="\n")
    end = chr(92)*2
    tex = ["Two project members, Muhammad Zaeem and Muhammad Musa Khan, independently rated the same "
           f"{len(paired)} captured email drafts. Each rated correctness, groundedness and clarity on an ordinal scale "
           "from does not meet to partly meets to meets the criterion. Personal links hid the other person's ratings "
           "and condition labels. The sample was chosen by a fixed hash among captured drafts, rather than by score.",
           "\\begin{table}[t]\\centering",
           "\\caption{Actual paired human judgments on selected AI email drafts. Agreement is exact ordinal agreement; $\\kappa$ uses observed reviewer marginals.}",
           "\\begin{tabular}{lrrr}\\toprule", "Criterion & Outputs & Agreement (\\%) & $\\kappa$ "+end, "\\midrule"]
    for criterion, values in review["agreement_by_criterion"].items():
        kappa = "--" if values["kappa"] is None else f"{values['kappa']:.3f}"
        tex.append(f"{criterion.capitalize()} & {values['n']} & {100*values['agreement']:.2f} & {kappa} "+end)
    tex += ["\\bottomrule\\end{tabular}\\end{table}",
            "The sample is small and ratings are concentrated in few categories. "
            "Raw agreement alone does not establish reliable agreement beyond the observed marginals. "
            "These ordinal judgments complement literal copying/address checks; they do not estimate factual hallucination on arbitrary prose."]
    target = ROOT / "submission/a4/paper/generated_human"
    target.mkdir(exist_ok=True)
    (target / "evaluation.tex").write_text("\n\n".join(tex)+"\n", encoding="utf-8", newline="\n")
    if review["both_confirm_original_plan"]:
        protocol = read_json(ROOT / "data/protocol.json")
        protocol.update(status="approved_from_actual_final_review_events", approved_by_students=True,
                        approval_source="results/a4_closeout/final_review_events.json",
                        approval_source_sha256=sha(events),
                        approval_proposal_sha256=review["protocol_source_sha256"],
                        approval_decisions=review["protocol_decisions"],
                        approved_at=max(datetime.fromisoformat(d["checked_at"]) for d in review["protocol_decisions"].values()).isoformat())
        (ROOT / "data/final_closeout/protocol_confirmed.json").write_text(json.dumps(protocol, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
