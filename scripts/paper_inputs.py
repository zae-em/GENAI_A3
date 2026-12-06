"""Tie a compiled paper to its source tree, including generated evidence tables."""
import hashlib

TEXT = {".tex", ".bib", ".cls", ".sty"}
ASSETS = {".png", ".jpg", ".jpeg", ".svg", ".eps", ".pdf"}
DIRECTORY = "submission/a4/paper"


def source_snapshot(root):
    files = {}
    for path in sorted((root / DIRECTORY).rglob("*")):
        if (not path.is_file() or path.suffix.lower() not in TEXT | ASSETS
                or path == root / DIRECTORY / "main.pdf"):
            continue
        content = path.read_bytes()
        if path.suffix.lower() in TEXT:
            content = content.replace(b"\r\n", b"\n")
        files[path.relative_to(root).as_posix()] = hashlib.sha256(content).hexdigest()
    if DIRECTORY+"/main.tex" not in files:
        raise ValueError("Paper source is absent")
    return {"schema": "paper_source_v1", "text_line_endings": "canonical LF", "files": files}


def verify_paper_inputs(root, report):
    recorded = report.get("source_snapshot")
    if recorded is None:
        raise ValueError("Paper build has no source snapshot; rebuild and inspect the current paper")
    current = source_snapshot(root)
    if current != recorded:
        changed = sorted(path for path in current["files"].keys() | recorded["files"].keys()
                         if current["files"].get(path) != recorded["files"].get(path))
        raise ValueError("Paper source changed after compilation; rebuild and inspect: "+", ".join(changed))
    pdf = root / report["file"]
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != report["sha256"]:
        raise ValueError("Paper PDF changed after compilation")

