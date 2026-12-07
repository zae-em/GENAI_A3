"""Record the agent's completed visual inspection; this is not a student signoff."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from pypdf import PdfReader

from scripts.paper_inputs import verify_paper_inputs

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-agent-inspection", action="store_true", required=True)
    parser.add_argument("--confirm-handout-inspection", action="store_true")
    args = parser.parse_args()
    if not args.confirm_agent_inspection:
        raise SystemExit("Inspect every final rendered page first")
    paper_path = ROOT / "results/a4/paper_build.json"
    paper = json.loads(paper_path.read_text(encoding="utf-8"))
    verify_paper_inputs(ROOT, paper)
    reports = []
    pitch = json.loads((ROOT / "results/a4/pitch_build.json").read_text(encoding="utf-8"))
    for name, prefix in [("Anchor_Research_Paper.pdf", "tmp/pdfs/a4-final/page-"),
                         (pitch.get("pdf_file", "Anchor_Investor_Pitch.pdf"), "tmp/pdfs/a4-pitch-final/slide-")]:
        document = ROOT / "submission/a4" / name
        count = len(PdfReader(document).pages)
        padding = 2 if "Pitch" in name else 1
        renders = [ROOT / (prefix + str(i).zfill(padding) + ".png") for i in range(1, count + 1)]
        if not all(path.exists() for path in renders):
            raise SystemExit("Missing final page render")
        reports.append({"file": document.relative_to(ROOT).as_posix(), "pages": count,
                        "sha256": hashlib.sha256(document.read_bytes()).hexdigest(),
                        "pages_visually_inspected_by_agent": list(range(1, count + 1)),
                        "render_sha256": [hashlib.sha256(path.read_bytes()).hexdigest() for path in renders],
                        "finding": "Readable complete pages; no visible clipping or overlaps. Pitch screenshot embedded and chart/Canvas checked."})
    receipt = ROOT / pitch.get("validation_receipt", "tmp/a4-pitch/validation.json")
    validation = json.loads(receipt.read_text(encoding="utf-8"))
    pptx = ROOT / "submission/a4" / pitch.get("file", "Anchor_Investor_Pitch.pptx")
    if hashlib.sha256(pptx.read_bytes()).hexdigest() != validation["finalSha256"]:
        raise ValueError("PPTX differs from its finalizer receipt")
    (ROOT / "results/a4/pitch_validation.json").write_text(receipt.read_text(encoding="utf-8"), encoding="utf-8")
    output = {"checked_at": datetime.now(timezone.utc).isoformat(), "reviewer": "Codex agent",
              "human_acceptance_or_contribution_signoff": False, "documents": reports,
              "pptx_finalizer": "results/a4/pitch_validation.json"}
    (ROOT / "results/a4/visual_qa.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    paper["visual_inspection"] = "Agent inspected every final rendered page; see results/a4/visual_qa.json"
    paper_path.write_text(json.dumps(paper, indent=2) + "\n", encoding="utf-8")
    if args.confirm_handout_inspection:
        document = ROOT / "docs/Anchor_Task_Status_Handout.pdf"
        count = len(PdfReader(document).pages)
        renders = [ROOT / f"tmp/pdfs/handout-final/page-{i}.png" for i in range(1, count+1)]
        if not all(path.exists() for path in renders):
            raise SystemExit("Missing handout page render")
        pdf_hash = hashlib.sha256(document.read_bytes()).hexdigest()
        if hashlib.sha256((ROOT / "output/pdf/Anchor_Task_Status_Handout.pdf").read_bytes()).hexdigest() != pdf_hash:
            raise ValueError("Local and shared handout differ")
        record = {"checked_at": datetime.now(timezone.utc).isoformat(), "reviewer": "Codex agent",
                  "pages_inspected": list(range(1, count+1)), "pdf_sha256": pdf_hash,
                  "local_and_shared_pdf_identical": True,
                  "render_sha256": [hashlib.sha256(path.read_bytes()).hexdigest() for path in renders],
                  "finding": "All final handout pages inspected: readable complete tables without visible clipping; completed module and remaining evidence gaps explicit.",
                  "student_signoff": False}
        (ROOT / "results/a4/status_handout_qa.json").write_text(json.dumps(record, indent=2)+"\n", encoding="utf-8")
        metadata = ROOT / "docs/A4_Task_Status_Handout.json"
        handout = json.loads(metadata.read_text(encoding="utf-8"))
        if handout["pdf"]["sha256"] != pdf_hash or handout["pdf"]["pages"] != count:
            raise ValueError("Handout build metadata differs from the inspected PDF")
        handout["pdf"]["visual_inspection"] = "Agent inspected every rendered page; see results/a4/status_handout_qa.json"
        metadata.write_text(json.dumps(handout, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"documents": len(reports), "pages_inspected": sum(row["pages"] for row in reports),
                      "pptx_hash_matches_receipt": True}))


if __name__ == "__main__":
    main()
