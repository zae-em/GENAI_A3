"""Compile the genuine IEEEtran conference source and record PDF evidence."""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from pypdf import PdfReader

from scripts.paper_inputs import source_snapshot

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--expanded", action="store_true", help="Build the authentic three-reviewer expansion")
    parser.add_argument("--engine", default=shutil.which("tectonic"))
    args = parser.parse_args()
    analysis_source = "results/a4_expanded" if args.expanded else "results/a4"
    result = json.loads((ROOT / analysis_source / "analysis.json").read_text(encoding="utf-8"))
    if not args.preview and result["status"] != "complete_limited_comparison":
        raise SystemExit("Final paper build refused: comparison has not completed")
    if not args.engine:
        raise SystemExit("Install the official Tectonic LaTeX compiler or provide --engine; no credentials are required")
    directory = ROOT / "submission/a4/paper"
    table_directory = "generated_expanded" if args.expanded else "generated"
    if "\\input{"+table_directory+"/numbers.tex}" not in (directory / "main.tex").read_text(encoding="utf-8"):
        raise SystemExit("Paper source and requested analysis version disagree")
    inputs = source_snapshot(ROOT)
    process = subprocess.run([args.engine, "--keep-logs", "main.tex"], cwd=directory, capture_output=True, text=True)
    (ROOT / "runtime/a4-paper-build.log").write_text(process.stdout+process.stderr, encoding="utf-8")
    if process.returncode:
        print((process.stdout+process.stderr)[-5000:])
        raise SystemExit(process.returncode)
    if source_snapshot(ROOT) != inputs:
        raise SystemExit("Paper source changed while the compiler ran; rebuild the stable source")
    pdf = directory / "main.pdf"
    pages = len(PdfReader(pdf).pages)
    if not args.preview and not 6 <= pages <= 10:
        raise SystemExit(f"Official page range not met: {pages}")
    destination = ROOT / "submission/a4" / ("Anchor_Paper_PREVIEW.pdf" if args.preview else "Anchor_Research_Paper.pdf")
    shutil.copyfile(pdf, destination)
    report = {"template": "IEEEtran conference", "pages": pages, "preview": args.preview,
              "analysis_status": result["status"], "analysis_source": analysis_source,
              "freeze_sha256": result["freeze_sha256"], "file": destination.relative_to(ROOT).as_posix(),
              "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
              "source_snapshot": inputs,
              "within_official_page_range": 6 <= pages <= 10,
              "visual_inspection": "Pending separate rendered-page inspection"}
    (ROOT / "results/a4/paper_build.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
