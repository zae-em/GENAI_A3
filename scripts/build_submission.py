"""Create the brief's track/AI declarations and a six-item submission index."""
import hashlib
import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from build_proposal import CONTENT, INK, LEFT, TEAL, WIDTH, setup_fonts, style
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Spacer

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "submission"


def main():
    setup_fonts()
    authorizations = json.loads((ROOT / "docs/authorizations.json").read_text())
    declarations = [
        ("Track declaration", "The project follows the R&amp;D Product track. Anchor is a multilingual coordination assistant with a visible, scope-aware instruction ledger. The research compares full history, summary only, and summary plus ledger on matched English, Urdu-script and Roman Urdu conversations."),
        ("Team and supervisor", "Muhammad Zaeem (23i-0684)<br/>Muhammad Abdullah Masood (23i-0756)<br/>Muhammad Musa Khan (23i-0526)<br/><b>Supervisor:</b> Akhter Jameel"),
        ("Approval evidence", "The team reported approval of the underlying product and the earlier title registration. The team subsequently requested the English product name Anchor. The original approval email or an actual meeting note, including track confirmation, has not been supplied. Attach that existing evidence before submission; this declaration does not impersonate the supervisor or replace it."),
        ("Repository and running application", "<link href='https://github.com/zae-em/GENAI_A3'>https://github.com/zae-em/GENAI_A3</link><br/>The source, setup instructions and local commit history are included. GitHub publishing was explicitly approved; the final package manifest records the verified remote commit. Instructor access has not been verified. The application runs locally at http://127.0.0.1:8501; no public product deployment is claimed. GCR submission has not been performed."),
        ("AI-tools declaration", "OpenAI Codex assisted with reading the assignment, implementation, tests, fictional development examples and draft labels, debugging, source review, proposal drafting, cost calculations and packaging. Qwen3-8B and Alif-1.0-8B-Instruct are local candidate models used in the product/development checks. No paid inference or model fine-tuning was used. AI-authored labels remain drafts until real human acceptance. Student contributions and signatures are not invented. The detailed declaration is in declarations/AI_TOOLS.md."),
        ("Evaluation evidence", "The accompanying dashboard contains measured engineering and development evidence and the complete acceptance checklist. Frozen held-out evaluations and the research pilot remain pending human checks. Engineering test passes are not AI accuracy. Negative development results are retained."),
    ]
    pdf = OUT / "Anchor_Submission_Declaration.pdf"
    c = canvas.Canvas(str(pdf), pagesize=(WIDTH, 841.89))
    c.setTitle("Anchor - track, repository and AI-tools declaration")
    c.setAuthor("Anchor team; AI assistance declared")
    c.setFillColor(TEAL)
    c.setFont("BodyBold", 29)
    c.drawString(LEFT, 779, "Anchor")
    c.setFont("Body", 12)
    c.drawString(LEFT, 758, "Submission declaration / AI-4009 Assignment 3")
    y = 730
    for heading, body in declarations:
        for item in [Paragraph("<b>"+heading+"</b>", style("declh", 11, 14)),
                     Spacer(1, 4), Paragraph(body, style("declbody", 9.5, 12.5)), Spacer(1, 13)]:
            height = item.wrap(CONTENT, 1000)[1]
            y -= height
            item.drawOn(c, LEFT, y)
    assert y >= 55, "Declaration needs editorial shortening"
    c.setStrokeColor(colors.HexColor("#D8E3E5"))
    c.line(LEFT, 42, WIDTH-45, 42)
    c.setFillColor(INK)
    c.setFont("Body", 8)
    c.drawString(LEFT, 28, "R&D PRODUCT | Prepared statement; no fabricated signature or approval document")
    c.save()
    text = "Anchor / Submission declarations\n\n" + "\n\n".join(h+"\n"+html.unescape(re.sub(r"<[^>]+>", "", b.replace("<br/>", "\n"))) for h, b in declarations)
    (OUT / "Submission_Declarations.txt").write_text(text+"\n", encoding="utf-8", newline="\n")
    approval = OUT / "Approval_Evidence"
    approval.mkdir(exist_ok=True)
    (approval / "ATTACH_EXISTING_APPROVAL.txt").write_text(
        "The official brief requires the supervisor approval email or an actual meeting note, with track confirmation.\n"
        "Supervisor: Akhter Jameel. Approval was reported by the team; no original document has been supplied.\n"
        "Place the existing evidence here before uploading the final package. No email, meeting, signature or approval date is invented.\n"
        "The product was renamed Anchor at the team's request; keep the course title registration consistent.\n",
        encoding="utf-8", newline="\n")
    items = [
        {"item": "Proposal with required sections and diagrams", "path": "submission/Anchor_Proposal.pdf", "status": "prepared"},
        {"item": "Supervisor approval email / actual meeting note", "path": "submission/Approval_Evidence/ATTACH_EXISTING_APPROVAL.txt", "status": "original evidence required"},
        {"item": "Track declaration, confirmed in supervisor approval", "path": "submission/Anchor_Submission_Declaration.pdf", "status": "declaration prepared; approval attachment required"},
        {"item": "GitHub link and deployment information", "path": "submission/Anchor_Submission_Declaration.pdf", "status": "link supplied; instructor access unverified"},
        {"item": "AI evaluation slides or dashboard", "path": "submission/Evidence_Dashboard.html", "status": "dashboard prepared; final held-out results pending"},
        {"item": "AI tools and purpose declaration", "path": "declarations/AI_TOOLS.md", "status": "prepared; team review required"},
    ]
    report = {"built_at": datetime.now(timezone.utc).isoformat(), "brief_section": "9. Submission and Demonstration",
              "product": "Anchor", "track": "R&D Product", "submission_items": items,
              "required_item_count": len(items), "fully_submission_ready": False,
              "supervisor_approval_user_confirmed": authorizations["supervisor_approval_user_confirmed"],
              "declaration_pages": len(PdfReader(pdf).pages), "declaration_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest()}
    (ROOT / "results/submission_build.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    rows = "".join(f"<tr><td>{html.escape(i['item'])}</td><td><a href='../{html.escape(i['path'])}'>{html.escape(i['path'])}</a></td><td>{html.escape(i['status'])}</td></tr>" for i in items)
    page = """<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Anchor submission index</title><style>body{background:#f3f7f7;color:#18333e;font:15px/1.6 Arial,sans-serif;margin:0}main{max-width:1000px;margin:36px auto;padding:28px;background:white}h1{font-size:42px;color:#007f80}table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;vertical-align:top;padding:12px;border-bottom:1px solid #d5e4e4}th{background:#007f80;color:white}a{color:#007f80;overflow-wrap:anywhere}.note{padding:14px;background:#fff0d5}li{margin:8px 0}</style><main><h1>Anchor</h1><p>AI-4009 Assignment 3 / R&amp;D Product<br/>Supervisor: Akhter Jameel</p><p>Muhammad Zaeem (23i-0684), Muhammad Abdullah Masood (23i-0756), Muhammad Musa Khan (23i-0526)</p><p class='note'>Prepared package. Required human-checked evaluation, genuine member contributions and original approval evidence remain outstanding; the package does not certify their completion.</p><h2>Official submission items</h2><table><tr><th>Requirement</th><th>Material</th><th>Status</th></tr>"""+rows+"""</table><h2>Supporting material</h2><ul><li><a href='../README.md'>Setup, source and evaluation commands</a></li><li><a href='Evidence_Dashboard.html'>Every acceptance line and its evidence</a></li><li><a href='../results/revised_pdf_audit.json'>Comparison of the three supplied PDF copies</a></li><li><a href='Official_Rubric_For_Student_Self_Evaluation.pdf'>Official rubric for genuine student self-evaluation</a></li><li><a href='../docs/HOW_ANCHOR_WORKS.md'>Plain-language system explanation</a></li></ul><p>The new PDFs are identical to their earlier copies. The English rename changes branding, not the research question or product scope. The package includes no private review links, keys, model weights or personal databases.</p></main></html>"""
    (OUT / "Submission_Index.html").write_text(page, encoding="utf-8", newline="\n")
    print(json.dumps({"declaration_pages": report["declaration_pages"], "required_items": len(items), "ready": False}))


if __name__ == "__main__":
    main()
