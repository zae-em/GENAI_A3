"""Read-only inventory/schema audit of the supplied ABSA folder and A4 PDFs.

No source data is changed, downloaded, labelled or copied into Anchor datasets.
Run with a Python environment containing pypdf; all other imports are standard library.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
PRUNE = {".git", ".venv", "venv", "__pycache__", "node_modules", ".pytest_cache", ".ipynb_checkpoints"}


def csv_schema(stream, maximum=12):
    reader = csv.DictReader(stream)
    rows = []
    for _ in range(maximum):
        row = next(reader, None)
        if row is None:
            break
        rows.append(row)
    fields = reader.fieldnames or []
    provenance = {key: dict(Counter(str(row.get(key, "")) for row in rows)) for key in fields
                  if key and any(word in key.lower() for word in ("annotat", "verif", "status", "sentiment", "language"))}
    return {"columns": fields, "sampled_rows": len(rows), "sample_metadata_counts": provenance,
            "possible_anchor_task_columns": [key for key in fields if key and key.lower() in
                {"instruction", "instructions", "conversation", "history", "scope_type", "valid_until", "tool", "ledger", "expected_action"}]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research", type=Path, default=Path("D:/Research"))
    args = parser.parse_args()
    csv.field_size_limit(20_000_000)
    research = args.research.resolve()
    inventory, schemas, archives, errors = [], {}, {}, []
    for directory, dirs, names in os.walk(research):
        dirs[:] = [name for name in dirs if name not in PRUNE]
        for name in sorted(names):
            path = Path(directory) / name
            relative = path.relative_to(research).as_posix()
            inventory.append({"path": relative, "bytes": path.stat().st_size, "suffix": path.suffix.lower()})
            try:
                if path.suffix.lower() == ".csv":
                    with path.open(encoding="utf-8-sig", errors="replace", newline="") as source:
                        schemas[relative] = csv_schema(source)
                elif path.suffix.lower() == ".zip":
                    with zipfile.ZipFile(path) as archive:
                        members = [entry for entry in archive.infolist() if not entry.is_dir()]
                        csv_members = [entry for entry in members if entry.filename.lower().endswith(".csv")]
                        samples = {}
                        # Inspect schemas inside archives without extracting or executing their contents.
                        for entry in csv_members[:8]:
                            with archive.open(entry) as binary, io.TextIOWrapper(binary, encoding="utf-8-sig", errors="replace", newline="") as source:
                                samples[entry.filename] = csv_schema(source)
                        archives[relative] = {"member_count": len(members), "suffix_counts": dict(Counter(Path(entry.filename).suffix.lower() for entry in members)),
                                              "members": [{"path": entry.filename, "bytes": entry.file_size} for entry in members], "sampled_csv_schemas": samples}
            except (OSError, ValueError, csv.Error, zipfile.BadZipFile) as exc:
                errors.append({"path": relative, "error": str(exc)})
    selected = ["Model/research_dataset_v3/03_annotation/absa_gold_dataset.csv",
                "Model/research_dataset_v3/03_annotation/annotation_status.csv",
                "Model/research_dataset_v3/04_dictionary/normalization_dictionary_approved.csv",
                "roman_urdu_mobile_electronics_absa_dataset_v2/good_reviews.csv"]
    full_counts = {}
    for relative in selected:
        path = research / relative
        if not path.exists():
            continue
        with path.open(encoding="utf-8-sig", errors="replace", newline="") as source:
            reader = csv.DictReader(source)
            counts, methods = 0, {}
            for row in reader:
                counts += 1
                for key, value in row.items():
                    if key and any(word in key.lower() for word in ("annotation_method", "annotator", "verification_status")):
                        methods.setdefault(key, Counter())[str(value)] += 1
        full_counts[relative] = {"rows": counts, "provenance_counts": {key: dict(value) for key, value in methods.items()}}
    pdfs, pdf_texts = {}, {}
    private = ROOT / "private/assignment4_audit"
    private.mkdir(parents=True, exist_ok=True)
    for name in ("Assignment#4.pdf", "Assignment_4_Evaluation_Rubric_Form.pdf"):
        path = Path("C:/Users/Hp/Downloads") / name
        reader = PdfReader(path)
        pages = [page.extract_text() or "" for page in reader.pages]
        pdf_texts[name] = " ".join(" ".join(pages).split())
        (private / (path.stem+".txt")).write_text("\n\n".join(f"=== PAGE {i+1} ===\n{text}" for i, text in enumerate(pages)), encoding="utf-8")
        pdfs[name] = {"source": str(path), "pages": len(pages), "read_all_pages": True}
    brief_text = pdf_texts["Assignment#4.pdf"]
    rubric_text = pdf_texts["Assignment_4_Evaluation_Rubric_Form.pdf"]
    minimum = int(re.search(r"normally at least (\d+) examples", brief_text)[1])
    assert int(re.search(r"normally at least (\d+) examples", rubric_text)[1]) == minimum
    words = {"two": 2, "three": 3}
    requirements = {
        "normal_minimum_held_out_examples_per_main_component": minimum,
        "smaller_sets_require_justification": "Smaller sets must be justified" in brief_text,
        "alternatives_minimum": words[re.search(r"at least (two) alternatives", brief_text)[1]],
        "generated_output_human_raters_minimum": words[re.search(r"at least (two) people", brief_text)[1]],
        "rd_repeated_runs_minimum": words[re.search(r"repeated runs \((three) or more", rubric_text)[1]],
        "rd_research_paper_page_range": [int(x) for x in re.search(r"Full research paper: (\d+) to (\d+) pages", brief_text).groups()],
        "public_product_deployment_required": "Public deployment:" in brief_text,
        "source": "Provided Assignment 4 brief and rubric; not a self-assigned score",
    }
    anchor = {}
    reviews_path = ROOT / "data/reviews.jsonl"
    reviews = [json.loads(line) for line in reviews_path.read_text(encoding="utf-8").splitlines() if line.strip()] if reviews_path.exists() else []
    for path in sorted((ROOT / "data/test").glob("*.jsonl")):
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        accepted = sum(any(r.get("item_id") == row["id"] and r.get("item_sha256") == hashlib.sha256(json.dumps(row, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
                           and r.get("role") == "student" and r.get("accepted") and r.get("reviewer") for r in reviews) for row in rows)
        anchor[path.relative_to(ROOT).as_posix()] = {"items": len(rows), "current_student_acceptances": accepted}
    report = {"generated_at": datetime.now(timezone.utc).isoformat(), "research_root": str(research),
              "scan_scope": "Inventory all non-environment files; CSV schemas and bounded samples; ZIP member inventory and bounded CSV samples; full counts on listed canonical data files. Pickles/model binaries not executed.",
              "file_count": len(inventory), "suffix_counts": dict(Counter(x["suffix"] for x in inventory)),
              "files": inventory, "csv_schemas": schemas, "archives": archives, "canonical_full_counts": full_counts,
              "pdfs": pdfs, "assignment4_requirements": requirements, "existing_anchor_test_drafts": anchor, "errors": errors,
              "source_data_changed": False, "data_downloaded": False, "human_records_created": False}
    (ROOT / "results/assignment4_data_audit.json").write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps({key: report[key] for key in ("file_count", "suffix_counts", "canonical_full_counts", "pdfs", "assignment4_requirements", "existing_anchor_test_drafts", "errors")}, indent=2))
    for path in selected:
        if path in schemas:
            print(path, json.dumps(schemas[path], ensure_ascii=False))
    print("Archive dataset member summaries:")
    for path, entry in archives.items():
        print(path, json.dumps({"member_count": entry["member_count"], "suffix_counts": entry["suffix_counts"],
                                "sampled_csv_schemas": entry["sampled_csv_schemas"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
