import hashlib

import pytest

from scripts.paper_inputs import DIRECTORY, source_snapshot, verify_paper_inputs


def built_paper(root):
    directory = root / DIRECTORY
    directory.mkdir(parents=True)
    (directory / "main.tex").write_bytes(b"\\input{generated/results.tex}\n")
    generated = directory / "generated"
    generated.mkdir()
    (generated / "results.tex").write_bytes(b"Actual score: 0\n")
    pdf = root / "submission/a4/paper.pdf"
    pdf.write_bytes(b"compiled fixture")
    return {"source_snapshot": source_snapshot(root), "file": pdf.relative_to(root).as_posix(),
            "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest()}


def test_changed_evidence_table_cannot_ship_with_old_pdf(tmp_path):
    report = built_paper(tmp_path)
    (tmp_path / DIRECTORY / "generated/results.tex").write_bytes(b"Actual score: 1\n")
    with pytest.raises(ValueError, match="results.tex"):
        verify_paper_inputs(tmp_path, report)


def test_source_snapshot_survives_windows_checkout_and_ignores_compiler_output(tmp_path):
    report = built_paper(tmp_path)
    (tmp_path / DIRECTORY / "main.tex").write_bytes(b"\\input{generated/results.tex}\r\n")
    (tmp_path / DIRECTORY / "main.pdf").write_bytes(b"compiler temporary")
    verify_paper_inputs(tmp_path, report)


def test_changed_or_unattested_pdf_requires_rebuild(tmp_path):
    report = built_paper(tmp_path)
    with pytest.raises(ValueError, match="no source snapshot"):
        verify_paper_inputs(tmp_path, {k: v for k, v in report.items() if k != "source_snapshot"})
    (tmp_path / report["file"]).write_bytes(b"a different PDF")
    with pytest.raises(ValueError, match="PDF changed"):
        verify_paper_inputs(tmp_path, report)
