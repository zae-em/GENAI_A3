"""Compare the user-supplied revised PDFs with their earlier versions; never infer requirements."""
import difflib
import hashlib
import json
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
DOWNLOADS = Path.home() / "Downloads"
NAMES = ["AI-4009_Assignment#3", "FACET_Sample_Proposal_RD_Product", "FACET_Sample_Proposal_Pure_Product"]


def extract(path):
    pages = [p.extract_text() or "" for p in PdfReader(path).pages]
    return pages, "\n\n".join(f"--- PAGE {i} ---\n{t}" for i, t in enumerate(pages, 1))


def main():
    out = ROOT / "private/revised_pdf_audit"
    out.mkdir(parents=True, exist_ok=True)
    report = {"sources": [], "authority": "Official brief/rubric requirements outrank sample content; samples supply structure, not project facts."}
    for name in NAMES:
        old, new = DOWNLOADS / f"{name}.pdf", DOWNLOADS / f"{name} (1).pdf"
        op, ot = extract(old)
        np, nt = extract(new)
        (out / f"{name}_revised.txt").write_text(nt, encoding="utf-8", newline="\n")
        # Whitespace-normalized comparison avoids line wrapping being mistaken for new content.
        old_words, new_words = " ".join(op).split(), " ".join(np).split()
        changes = []
        for tag, a, b, c, d in difflib.SequenceMatcher(None, old_words, new_words, autojunk=False).get_opcodes():
            if tag != "equal":
                changes.append({"operation": tag, "before": " ".join(old_words[a:b]), "after": " ".join(new_words[c:d]),
                                "before_context": " ".join(old_words[max(0,a-18):a]), "after_context": " ".join(new_words[d:d+18])})
        record = {"original_filename": old.name, "revised_filename": new.name,
                  "old_pages": len(op), "new_pages": len(np),
                  "old_sha256": hashlib.sha256(old.read_bytes()).hexdigest(),
                  "new_sha256": hashlib.sha256(new.read_bytes()).hexdigest(),
                  "old_words": len(old_words), "new_words": len(new_words), "changes": changes}
        report["sources"].append(record)
    (ROOT / "results/revised_pdf_audit.json").write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
