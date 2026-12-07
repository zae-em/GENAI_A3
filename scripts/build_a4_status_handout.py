"""Build a plain-language, evidence-backed completed/remaining task handout."""
import hashlib
import html
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from scripts.memory_module_paths import active_memory_module

ROOT = Path(__file__).resolve().parents[1]
INK = colors.HexColor("#173e35")
TEAL = colors.HexColor("#167a63")
MUTED = colors.HexColor("#49665e")
PALE = colors.HexColor("#eef5f1")


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def main():
    now = datetime.now(ZoneInfo("Asia/Karachi"))
    state = read("knowledge/STATE.json")
    analysis_source = state.get("active_results", "results/a4")
    analysis = read(analysis_source+"/analysis.json")
    tests = read("results/verification.json")
    paper = read("results/a4/paper_build.json")
    pitch = read("results/a4/pitch_build.json")
    package = read("dist/assignment4_package_verification.json")
    ci = read("dist/assignment4_final_ci.json")
    reproduction = read("results/a4/reproduction_check.json")
    compose = read("results/a4/compose_verification.json")
    human = read("results/a4_closeout/human_evaluation.json")
    final_review = read("results/a4_closeout/final_review_sync.json")
    availability = read("results/a4/availability_check.json")
    module_path = ROOT / (active_memory_module()["out"]+"/scored.json")
    module = json.loads(module_path.read_text(encoding="utf-8")) if module_path.exists() else {}
    module_complete = module.get("status") == "complete_development_calibration"
    if analysis["status"] != "complete_limited_comparison" or not reproduction["passed"]:
        raise ValueError("The completed-work evidence is not present")
    if not tests["all_checks_passed"] or compose["status"] != "passed":
        raise ValueError("Engineering evidence does not support the handout")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    accepted = sum(state["accepted_item_counts"].values())
    extraction = next(r["n"] for r in analysis["summaries"] if r["variant"] == "E2" and r["language"] == "all")
    agent = next(r["n"] for r in analysis["summaries"] if r["variant"] == "A1" and r["language"] == "all")
    failed_items = len({row["id"] for row in read(analysis_source+"/errors.json")})
    sections = [
        {"title": "Work completed", "subtitle": "Working product, engineering and team access", "groups": [
            ("Product delivered", [
                ("Chat and local AI", "English, Urdu script and Roman Urdu interface; local Qwen inference and official tokenizer. Alif is retained as a development candidate."),
                ("Visible instructions", "Propose, confirm, cancel, edit, replace and revoke rules. Original rules remain active until an edit is confirmed. Code checks expiry, ownership and stale edits."),
                ("Safe action flow", "Structured action proposals, supported-tool validation, active-rule guard and email approval-time recheck. Explicit Action request avoids lasting-rule routing."),
                ("Tasks and reminders", "Add, edit, complete, reopen and delete tasks. Queue persistent reminders and record local delivery. The consented generic ntfy setup test is recorded."),
                ("Drafts and compaction", "Create and approve email drafts; compact older chat under a token budget with a separate active ledger. Email is not sent."),
                ("Error handling", "Clarification, schema/source checks, model-outage handling, forwarded-text isolation and notification consent controls are implemented."),
            ]),
            ("Engineering and sharing delivered", [
                ("Application services", "FastAPI, Streamlit, SQLite, migrations and dedicated scheduler. Isolated Compose startup and host model/tokenizer access passed."),
                ("Software checks", f"{tests['passed']} engineering tests and lint passed. Hosted GitHub tests, model-free rescoring and image build succeeded at the recorded commit."),
                ("Logs and access control", "User-scoped access, protected fictional demo, rule/task audit chain, model/prompt versions, tokens, latency, errors, guard decisions and approval outcomes."),
                ("Portable source", "Shared source on GitHub main; dependencies, configuration examples, secret checks and genuine agent-authored history. Private state and weights excluded."),
                ("Team handoff", "Knowledge base, setup/runbook, viva guide, agent onboarding prompt, sanitized review-app source and a GitHub release with a matching asset digest."),
            ]),
        ]},
        {"title": "Evidence and files completed", "subtitle": "The available component experiment is complete; the original memory study is not", "groups": [
            ("Data and evaluation delivered", [
                ("Actual accepted reviews", f"{accepted} accepted development/test items in the final Zaeem/Musa freeze. Abdullah's authentic records and the earlier expanded analysis remain historical. Flagged and unreviewed items stay excluded."),
                ("Final human round", f"{final_review['accepted_dev_items']} additional Urdu development stories accepted. Two students rated the same {human['outputs']} actual drafts. Correctness agreement {100*human['agreement']['correctness']['agreement']:.1f}%, kappa {human['agreement']['correctness']['kappa']:.2f}. Small sample and concentrated ratings limit reliability claims."),
                ("Frozen component subset", f"{extraction} extraction cases and {agent} agent cases are pinned with review, prompt and inference-source hashes. The final analysis uses the preserved two-reviewer freeze under the latest owner instruction."),
                ("Real inference completed", f"All {analysis['observations']} of {analysis['expected_observations']} planned condition/item observations are saved: keyword versus model extraction, and agent planning without/with ledger context."),
                ("Metrics and failures", f"Re-runnable exact-field, detection, scope, validity, tool/argument/permission metrics; grouped splits, paired uncertainty and error analysis covering {failed_items} distinct failed items."),
                ("Performance evidence", "Measured local CPU latency, token counts and failures; model/API fee distinguished from unmeasured equipment, electricity and internet cost. Funding budget is a planning estimate."),
                ("Reproduction verified", "A separate Git clone regenerated the same CSV and paper tables without private assets or model requests. Raw predictions and frozen keys were preserved."),
            ]),
            ("Documents and submission assets delivered", [
                ("Research paper", f"{paper['pages']}-page IEEE-format paper, editable LaTeX source, checked primary references, generated results, weak/negative findings and explicit limitations."),
                ("Pitch and Canvas", f"Editable {pitch['slide_count']}-slide pitch, viewing PDF, updated Lean Canvas appendix and a script-calculated cost/funding plan."),
                ("Technical documents", "README, architecture/data model, AI-versus-code explanation, AI card, AI tools declaration, deployment/reproduction guides and evidence checklist."),
                ("Archive and history", "Submission packaging includes source, observations, data/configs, documents and genuine Git bundle. Historical release evidence stays separate; the new local archive is verified by its packaging report. Original Assignment 3 ZIP preserved."),
            ]),
        ]},
    ]
    remaining = [
        ("Connect email and Calendar", "The team deferred live connection and delivery verification to onsite. Approved exports and account adapters are available.", "Owner at the demonstration"),
        ("Original memory-study evidence", "Submitted development checks and historical plan decisions are recorded. Current permitted language coverage is incomplete. Held-out conversations are absent and collection is closed; no more forms are requested.", "Disclosed evidence limitation"),
        ("Historical memory comparison", "The old candidate capture was stopped and its calibration cancelled under the reviewer restriction. Its observations are preserved. The new bilingual module is separate and supplies no held-out result.", "Disclosed evidence limitation"),
        ("Finish deployment evidence", ("Latest public health check failed; use the working local demo. " if not availability.get("http_reachable") else "Latest passive health check passed. ")+"Ensure access during assessment and instructor receipt of the private code. Temporary access needs the host awake; no durable uptime is established.", "Hosting decision + access check"),
        ("Finish operating-cost evidence", "If claiming full running cost or public-load performance, measure equipment/electricity/internet and realistic public-load latency/reliability.", "Measurements; no spending without approval"),
        ("Record real team work", "Each member must understand and actually perform/review their contributions; record genuine work and prepare the live workflow, difficult cases and viva.", "Registered group"),
        ("Course submission and rubric", "Use the new verified ZIP and its evidence checklist. The group completes its rubric manually and submits through the course portal; no score, signature or portal submission is invented.", "Group / evaluator"),
    ]
    if (ROOT / active_memory_module()["study"]).exists():
        if module_complete:
            evidence_rows = sections[1]["groups"][0][1]
            position = next(i for i, row in enumerate(evidence_rows) if row[0] == "Performance evidence")
            evidence_rows[position] = ("Bilingual memory module", f"All {module['observations']} planned development observations saved, including exact M0 reuse. Summary-only and summary-plus-ledger use registered seeds. One inspected English/Urdu story; no held-out or Roman Urdu claim. Actual timings/errors retained.")
        else:
            remaining.insert(0, ("Finish new memory module", "The separately registered English/Urdu development run is active. Preserve all outcomes, rescore its shared logs, and update the paper and ZIP after completion.", "Local compute and reporting"))
    counts = {"accepted_items": accepted, "extraction_test_cases": extraction, "agent_test_cases": agent,
              "observations": analysis["observations"], "expected_observations": analysis["expected_observations"],
              "engineering_tests_passed": tests["passed"], "paper_pages": paper["pages"], "pitch_slides": pitch["slide_count"],
              "distinct_failed_items": failed_items,
              "hosted_ci_success_recorded": any(r["conclusion"] == "success" for r in ci["runs"])}
    record = {"generated_at": now.isoformat(), "timezone": "Asia/Karachi", "source_commit": head,
              "experiment_status": analysis["status"], "full_assignment_complete": False,
              "review_collection_closed": state["review_collection_closed"], "counts_from_saved_evidence": counts,
              "completed_sections": sections, "remaining": remaining,
              "original_submission_zip": package["archive"], "original_submission_zip_sha256": package["sha256"],
              "evidence_sources": ["docs/A4_CHECKLIST.md", "docs/A4_SCOPE_AUDIT.md", "knowledge/STATE.json",
                                   analysis_source+"/analysis.json", "results/verification.json", "results/a4/compose_verification.json",
                                   "results/a4/reproduction_check.json", "results/a4/visual_qa.json",
                                   "dist/assignment4_package_verification.json", "dist/assignment4_final_ci.json"]}

    font_dir = Path("C:/Windows/Fonts")
    for name, file in (("Handout", "arial.ttf"), ("HandoutBold", "arialbd.ttf")):
        pdfmetrics.registerFont(TTFont(name, str(font_dir / file)))
    pdfmetrics.registerFontFamily("Handout", normal="Handout", bold="HandoutBold", italic="Handout", boldItalic="HandoutBold")
    styles = {
        "title": ParagraphStyle("title", fontName="HandoutBold", fontSize=25, leading=29, textColor=INK, spaceAfter=5),
        "sub": ParagraphStyle("sub", fontName="Handout", fontSize=10, leading=14, textColor=MUTED, spaceAfter=14),
        "section": ParagraphStyle("section", fontName="HandoutBold", fontSize=12, leading=16, textColor=TEAL, spaceBefore=12, spaceAfter=7),
        "body": ParagraphStyle("body", fontName="Handout", fontSize=9.4, leading=12.8, textColor=INK, alignment=TA_LEFT),
        "label": ParagraphStyle("label", fontName="HandoutBold", fontSize=9.4, leading=12.8, textColor=INK),
        "small": ParagraphStyle("small", fontName="Handout", fontSize=8, leading=10.5, textColor=MUTED),
        "tablehead": ParagraphStyle("tablehead", fontName="HandoutBold", fontSize=9.1, leading=12, textColor=colors.white),
    }
    def para(value, kind="body"):
        return Paragraph(html.escape(value), styles[kind])

    width = A4[0] - 86
    def grid(headers, rows, widths):
        data = [[para(x, "tablehead") for x in headers]]
        data += [[para(value, "label" if i == 0 else "body") for i, value in enumerate(row)] for row in rows]
        table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), INK), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PALE, colors.white]),
            ("LINEBELOW", (0, 0), (-1, -1), .35, colors.HexColor("#d5e2da")),
        ]))
        return table

    stamp = now.strftime("%d %B %Y")
    footer_note = "Status snapshot, not a student signoff or a guarantee that the live link is currently available."
    def footer(canvas, document):
        canvas.setStrokeColor(colors.HexColor("#d5e2da"))
        canvas.line(43, 40, A4[0] - 43, 40)
        canvas.setFillColor(MUTED)
        canvas.setFont("Handout", 7)
        canvas.drawString(43, 28, f"Anchor | {stamp} | Source {head[:12]}")
        canvas.drawRightString(A4[0] - 43, 28, f"Page {document.page}")

    story = []
    for i, section in enumerate(sections):
        if i:
            story.append(PageBreak())
        story += [para("Anchor | " + section["title"], "title"), para(section["subtitle"], "sub")]
        if not i:
            story += [para("AI-4009 Assignment 4 - R&D Product | " + stamp, "small"), Spacer(1, 7),
                      para("Group: Muhammad Zaeem (23i-0684), Muhammad Abdullah Masood (23i-0756), Muhammad Musa Khan (23i-0526). Supervisor: Akhter Jameel.", "small"), Spacer(1, 10)]
        for title, rows in section["groups"]:
            story.append(KeepTogether([para(title, "section"), grid(["Area", "Completed work"], rows, [112, width - 112])]))
        if i == 0:
            story += [Spacer(1, 10), para("Status: the implemented product and limited component comparison are delivered. Full original product/research scope remains incomplete; see the remaining-work page.", "small")]
        else:
            story += [Spacer(1, 10), para("Limits: smaller uneven accepted test sets; no independent language-reader signoff; accepted-only selection; weak or negative findings are retained. Successful software tests do not establish AI accuracy or long-memory improvement.", "small")]
        story += [Spacer(1, 7), para(footer_note, "small")]
    story += [PageBreak(), para("Anchor | Work remaining", "title"),
              para("What must still be implemented, measured, agreed or performed by people", "sub")]
    story += [grid(["Remaining task", "Next action / evidence needed", "Needs"], remaining, [108, width - 216, 108]), Spacer(1, 10),
              para("Both final forms are complete: development checks, plan decisions and paired AI-output ratings are recorded. No response is attributed to another person.", "small"),
              Spacer(1, 6), para("The extraction and agent evaluation is complete. The historical candidate run stays closed; the separate bilingual module has its own status above. Collection is closed; no new forms are requested. Retain the original-study gaps.", "small"),
              Spacer(1, 6), para("Audit sources: docs/A4_CHECKLIST.md, docs/A4_SCOPE_AUDIT.md and the results/a4 evidence files. Full readiness remains false. Manual rubric completion and live attendance are student/evaluator tasks.", "small")]
    output = ROOT / "output/pdf/Anchor_Task_Status_Handout.pdf"
    output.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(str(output), pagesize=A4, rightMargin=43, leftMargin=43,
                      topMargin=39, bottomMargin=53, title="Anchor - Completed and Remaining Tasks",
                      author="Anchor project group; Codex assistance declared").build(story, onFirstPage=footer, onLaterPages=footer)
    pages = len(PdfReader(output).pages)
    if pages != 3:
        raise ValueError(f"Handout should be three readable pages; layout produced {pages}")
    text = " ".join("\n".join(page.extract_text() for page in PdfReader(output).pages).split())
    for needle in ("Work completed", "Work remaining", "Connect email and Calendar", "Final human round"):
        if needle not in text:
            raise ValueError("Missing handout section: " + needle)
    shared_pdf = ROOT / "docs/Anchor_Task_Status_Handout.pdf"
    shutil.copyfile(output, shared_pdf)
    record["pdf"] = {"path": shared_pdf.relative_to(ROOT).as_posix(), "pages": pages,
                     "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
                     "visual_inspection": "Pending rendered-page inspection"}
    (ROOT / "docs/A4_Task_Status_Handout.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    escaped = html.escape
    html_sections = []
    for section in sections:
        body = [f"<section><h1>{escaped(section['title'])}</h1><p>{escaped(section['subtitle'])}</p>"]
        for title, rows in section["groups"]:
            body += [f"<h2>{escaped(title)}</h2><table><thead><tr><th>Area</th><th>Completed work</th></tr></thead><tbody>"]
            body += ["<tr>" + "".join(f"<td>{escaped(cell)}</td>" for cell in row) + "</tr>" for row in rows]
            body += ["</tbody></table>"]
        html_sections.append("".join(body) + "</section>")
    pending = "".join("<tr>" + "".join(f"<td>{escaped(cell)}</td>" for cell in row) + "</tr>" for row in remaining)
    html_sections.append("<section><h1>Work remaining</h1><table><thead><tr><th>Task</th><th>Next action</th><th>Needs</th></tr></thead><tbody>" + pending + "</tbody></table><p>Both final forms are complete. The original held-out memory study remains unfinished.</p></section>")
    page = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Anchor task status handout</title><style>body{font:16px/1.5 Arial,sans-serif;color:#173e35;background:#f5f9f6;margin:0}main{max-width:1050px;margin:auto;padding:30px}h1{font-size:30px}h2{font-size:21px}section{background:white;padding:24px;margin:20px 0}table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;vertical-align:top;padding:10px;border-bottom:1px solid #d5e2da}th{color:white;background:#173e35}tr:nth-child(even){background:#eef5f1}.status{background:#fff2db;padding:18px}@media print{body{background:white}main{padding:0}section{page-break-after:always;margin:0;padding:0}table{font-size:10pt}td,th{padding:6pt}}a{color:#167a63}</style><main><h1>Anchor - Completed and remaining tasks</h1>"""
    page += f"<p>{escaped(stamp)} | Evidence snapshot from {escaped(head[:12])}</p><p class='status'><b>Limited component evaluation complete. Full assignment scope incomplete.</b> This is a task handout, not a filled marking rubric or human signoff.</p>"
    page += "".join(html_sections) + "<p>Sources: <a href='A4_CHECKLIST.md'>evidence checklist</a> and <a href='A4_SCOPE_AUDIT.md'>original-scope audit</a>. The original ZIP is unchanged by this handout.</p></main></html>"
    (ROOT / "docs/Anchor_Task_Status_Handout.html").write_text(page, encoding="utf-8")
    if hashlib.sha256(Path(package["archive"]).read_bytes()).hexdigest() != package["sha256"]:
        raise ValueError("Existing submission ZIP changed")
    print(json.dumps({"pdf": str(output), "shared_pdf": str(shared_pdf), "pages": pages,
                      "html": "docs/Anchor_Task_Status_Handout.html", "original_zip_unchanged": True}, indent=2))


if __name__ == "__main__":
    main()
