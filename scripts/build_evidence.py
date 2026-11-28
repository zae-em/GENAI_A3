"""Build an honest, offline evidence dashboard and Section 13 checklist from repository outputs."""
import html
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path, default=None):
    file = ROOT / path
    return json.loads(file.read_text(encoding="utf-8")) if file.is_file() else (default or {})


def main():
    verification = read("results/verification.json")
    proposal = read("results/proposal_build.json")
    visual = read("results/proposal_visual_qa.json")
    workflow = read("results/workflow_check.json")
    integration = read("results/notification_integration.json")
    audit = read("results/data_audit.json")
    reproduction = read("results/reproduction_check.json")
    protocol = read("data/protocol.json")
    costs = read("results/costs.json")
    authorizations = read("docs/authorizations.json")
    references = read("proposal/references.json", [])
    brief_audit = read("results/revised_pdf_audit.json")
    submission = read("results/submission_build.json")
    reference_review = read("results/reference_review.json")
    references_checked = bool(references) and len(reference_review.get("references", [])) == len(references) and all(
        x.get("claim_checked") for x in reference_review.get("references", []))
    test_files = list((ROOT / "data/test").glob("*.jsonl"))
    counts = {p.name: sum(bool(line.strip()) for line in p.read_text(encoding="utf-8").splitlines()) for p in test_files}
    frozen = (ROOT / "data/freeze.json").is_file()
    final_files = ["results/extraction.json", "results/agent.json", "results/pilot.json", "results/latency.json", "results/error_analysis.json"]
    final_results_present = all((ROOT / p).is_file() for p in final_files)
    checklist = [
        ("S13-01", "Proposal has all required sections, tables, diagrams, track, team, research and business plan.",
         "PASS" if proposal.get("numbered_sections") == 13 and proposal.get("within_official_page_range") and visual.get("all_pages_visually_checked") and visual.get("pdf_sha256") == proposal.get("sha256") else "PENDING",
         ["submission/Anchor_Proposal.pdf", "results/proposal_build.json", "results/proposal_visual_qa.json"],
         "Student approval of the final proposal is still required; structural and visual checks do not imply student signoff."),
        ("S13-02", "Every cited reference opened; metadata and attributed claims checked.", "PASS" if references_checked else "PENDING",
         ["proposal/references.json", "results/reference_review.json"], "Reading scope is recorded. Abstract-based claims are limited accordingly; preprints are identified."),
        ("S13-03", "Real chat, extraction, confirmation, ledger, compaction, guarded approval and scheduled reminder work end to end.",
         "PARTIAL" if workflow.get("all_checks_passed") else "PENDING",
         ["results/workflow_check.json", "results/web_check.json", "results/notification_integration.json"],
         "Telegram was replaced by user-approved web/ntfy. Actual local workflow and external setup are separate evidence. Human browser display and scheduled external alert have not been certified."),
        ("S13-04", "Each AI component has at least 50 frozen held-out items with actual checker records.", "PENDING",
         ["results/data_audit.json", "data/protocol.json", "data/annotation_guidelines.md", "web/review_app.py"],
         "No checked held-out sets or committed freeze exists. Development drafts cannot satisfy this requirement."),
        ("S13-05", "Every reported metric, baseline, interval, latency and cost comes from a committed rerunnable script.",
         "PARTIAL", ["eval/", "scripts/verify.py", "scripts/calculate_costs.py", "results/costs.json", "results/dev_smoke_qwen.json"],
         "Engineering/development timing and cost estimates are real script outputs. Held-out comparisons and research intervals are not yet available."),
        ("S13-06", "At least ten real failures grouped by cause with planned fixes.", "PARTIAL",
         ["results/development_analysis.json", "results/dev_smoke_qwen_initial.json", "results/extraction_diagnostic.json", "docs/DEVELOPMENT_FINDINGS.md"],
         "The script groups actual setup and development observations with fixes. Repeated inputs across setup states are not distinct held-out quality examples; final quality error analysis remains pending."),
        ("S13-07", "Pilot interval and main-study sample-size calculation reported without a language-difference claim.", "PENDING",
         ["eval/run_pilot.py", "eval/stats.py", "data/protocol.json"],
         "The student-selected delta and agreed reader ID are recorded. Checked pilot labels and final runs are still missing. Statistical code is not a research result."),
        ("S13-08", "Dates, counts and permissions are computed by code; resolver and guard tests pass.",
         "PASS" if verification.get("all_checks_passed") else "PENDING",
         ["app/memory/scope.py", "app/agent/guard.py", "tests/test_scope.py", "tests/test_guard.py", "results/verification.json"],
         "The model copies time phrases; Python resolves validity, token counts, ownership and execution constraints."),
        ("S13-09", "README setup works on a clean machine and pytest passes.",
         "PARTIAL", ["README.md", "requirements.lock", "results/reproduction_check.json", "results/verification.json"],
         "A fresh virtual environment on the same laptop is tested where possible; this is not an independent clean-machine or Docker certification."),
        ("S13-10", "Every member has meaningful genuine commits; AI assistance declaration written.", "PARTIAL",
         ["declarations/AI_TOOLS.md", "submission/Student_Review.txt"],
         "AI declaration is drafted. Codex commits are attributed to Codex; genuine student work/review commits and confirmation remain outstanding."),
        ("S13-11", "No paid use, model/data download, remote push, external send or submission without explicit approval.",
         "PASS", ["docs/authorizations.json", "results/model_downloads.json", "results/notification_integration.json"],
         "Both model/tokenizer downloads, one generic setup message, protected review sharing and GitHub publishing were explicitly approved. No paid resources, new accounts or GCR submission were used."),
    ]
    report = {"generated_at": datetime.now(timezone.utc).isoformat(), "fully_submission_ready": False,
              "reason": "Required human acceptance, held-out evaluations and genuine member contributions are incomplete.",
              "supervisor": authorizations["supervisor"], "supervisor_approval": "user-confirmed, no document supplied",
              "test_item_counts": counts, "freeze_file_present": frozen, "all_final_results_present": final_results_present,
              "protocol_approved_by_students": protocol.get("approved_by_students", False),
              "user_requested_handling": {key: authorizations.get(key) for key in
                                          ["rubric_completion", "final_evaluations", "review_records"]},
              "official_submission_items": submission.get("submission_items", []),
              "revised_pdfs_identical": all(s["old_sha256"] == s["new_sha256"] for s in brief_audit.get("sources", [])) if brief_audit else None,
              "functional_tests": {k: verification.get(k) for k in ["functional_test_cases", "passed", "failed", "all_checks_passed"]},
              "checklist": [{"id": i, "requirement": req, "status": status, "evidence": files, "limitation": note}
                            for i, req, status, files, note in checklist]}
    report["checklist_status_counts"] = {s: sum(c[2] == s for c in checklist) for s in ["PASS", "PARTIAL", "PENDING"]}
    (ROOT / "results/readiness.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    rows = []
    for item in report["checklist"]:
        links = " ".join(f"<a href='../{html.escape(p, quote=True)}'>{html.escape(p)}</a>" for p in item["evidence"])
        rows.append(f"<article data-status='{item['status']}'><span class='badge {item['status']}'>{item['status']}</span>"
                    f"<h3>{item['id']}: {html.escape(item['requirement'])}</h3><p>{html.escape(item['limitation'])}</p><div class='links'>{links}</div></article>")
    numbers = report["functional_tests"]
    metric_cards = [("Engineering tests passed", str(numbers.get("passed"))),
                    ("Proposal pages", str(proposal.get("pages"))),
                    ("Verified research references", str(sum(isinstance(x["id"], int) for x in references))),
                    ("Held-out AI accuracy", "Not measured")]
    smoke_reports = {p.stem: read(p.relative_to(ROOT).as_posix()) for p in sorted((ROOT / "results").glob("dev_smoke_*.json"))}
    smoke = "".join(f"<details><summary>{html.escape(name)}</summary><pre>{html.escape(json.dumps(value,indent=2,ensure_ascii=False))}</pre></details>" for name, value in smoke_reports.items())
    source_reports = {"PDF comparison": brief_audit, "Official submission items": submission,
                      "Actual final-evaluation gate": read("results/final_evaluation_gate.json"),
                      "Test draft authoring and prompt hashes": read("results/test_draft_authoring.json"),
                      "Development failures and measured timings": read("results/development_analysis.json"),
                      "Public review form check": read("results/live_review_check.json"),
                      "Real workflow": workflow, "External setup": integration, "Data audit": audit,
                      "Cost calculation": costs, "Reproduction": reproduction}
    details = "".join(f"<details><summary>{html.escape(name)}</summary><pre>{html.escape(json.dumps(value, indent=2, ensure_ascii=False))}</pre></details>" for name, value in source_reports.items())
    page = """<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>Anchor evidence dashboard</title><style>
body{margin:0;background:#f3f7f7;color:#19343d;font:15px/1.55 Arial,sans-serif}main{max-width:1100px;margin:auto;padding:36px 24px}h1{font-size:42px;margin:0;color:#007f80}h2{margin-top:34px}p{max-width:95ch}.notice{background:#fff1d9;border-left:4px solid #aa6a12;padding:16px}.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin:24px 0}.card,article,details{background:white;border:1px solid #d7e4e4;border-radius:8px;padding:18px;margin:12px 0}.value{font-size:29px;font-weight:bold;color:#007f80}.label{font-size:12px;color:#526771}article h3{font-size:17px;margin:4px 95px 8px 0}.badge{float:right;font-size:11px;padding:5px 9px;border-radius:4px}.PASS{background:#d5f0e4;color:#135b43}.PARTIAL{background:#fff0d1;color:#79500d}.PENDING{background:#fbe1dc;color:#8a3322}.links{display:flex;flex-wrap:wrap;gap:7px}.links a{font-size:12px;background:#eaf4f3;padding:4px 7px;border-radius:4px;color:#00696b}a{color:#007f80}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.6 Consolas,monospace}summary{cursor:pointer;font-weight:bold}button{padding:9px 15px;margin-right:8px;background:white;border:1px solid #aac8c8;border-radius:5px;cursor:pointer}.small{font-size:12px;color:#556a74}@media(max-width:700px){.cards{grid-template-columns:repeat(2,1fr)}article h3{margin-right:0}.badge{float:none}}
</style><main><h1>Anchor / evidence</h1><p>AI-4009 Assignment 3 - R&amp;D Product<br/>Supervisor: Akhter Jameel</p>
<div class='notice'><b>Packaged implementation and proposal; final acceptance pending.</b><br/>Checked held-out labels, frozen final runs, the research result and genuine member contributions are still required. No scores or human signoffs are fabricated.</div>
<p><a href='Submission_Index.html'>Submission index</a> &nbsp; <a href='Anchor_Proposal.pdf'>Open proposal PDF</a> &nbsp; <a href='Anchor_Proposal.html'>Editable HTML</a> &nbsp; <a href='../README.md'>Setup and evaluation</a> &nbsp; <a href='../declarations/AI_TOOLS.md'>AI declaration</a></p>
"""
    page += "<div class='cards'>" + "".join(f"<div class='card'><div class='value'>{html.escape(v)}</div><div class='label'>{html.escape(k)}</div></div>" for k, v in metric_cards) + "</div>"
    page += "<p class='small'>Engineering tests use controlled fixtures. Real-model development checks below use fictional authored inputs; neither is held-out AI accuracy. The external setup acknowledgement/read-back is separate from human browser display.</p>"
    page += "<h2>Section 13 - every acceptance line</h2><p>Each item links the evidence and states its limits.</p><div>" + "".join(f"<button onclick=\"filter('{status}')\">{status}</button>" for status in ["ALL", "PASS", "PARTIAL", "PENDING"]) + "</div>" + "".join(rows)
    page += "<h2>Actual development model outputs</h2><p class='small'>Older measured outputs retain the former product/model names. Historical evidence is not rewritten as a new run. The current workflow report identifies its actual model and configuration.</p>" + smoke
    page += "<h2>Raw evidence and calculations</h2>" + details
    page += "<h2>Human checks and agreed timing</h2><p>Students review the final proposal and AI declaration; accept each evaluation item; arrange independent language checks under an anonymous ID; approve the protocol; freeze accepted data and prompts before final runs; and record real member contributions. The student-selected research difference and agreed reader ID are recorded in the protocol. Final evaluations are deferred to the next phase, subject to genuine review and freeze gates; see <a href='REVIEW_STATUS.txt'>the actual gate and review status</a>. The team will complete the rubric manually on demo day; no scores are prefilled. Existing submitted reviews are retained, and unperformed checks are not recorded on anyone's behalf. Supervisor approval and title registration are user-confirmed; the official brief still requires an approval email or actual meeting note, including track confirmation. No reader name or separate demonstration materials are included.</p>"
    page += "<p class='small'>Generated by scripts/build_evidence.py from repository files. GitHub publishing was approved; the final package manifest verifies its remote commit. GCR submission has not been performed.</p></main><script>function filter(s){document.querySelectorAll('article[data-status]').forEach(x=>x.hidden=s!=='ALL'&&x.dataset.status!==s)}</script></html>"
    (ROOT / "submission/Evidence_Dashboard.html").write_text(page, encoding="utf-8", newline="\n")
    print(json.dumps({"fully_submission_ready": False, "checklist_status_counts": report["checklist_status_counts"]}))


if __name__ == "__main__":
    main()
