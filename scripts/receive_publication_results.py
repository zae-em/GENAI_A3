"""Safely import a downloaded pilot ZIP, verify its frozen protocol, and rescore it."""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path, PurePosixPath

from research.pilot_v1.analyze import analyze
from research.pilot_v1.runtime import ROOT, now
from research.pilot_v1.study import REGISTRATION
from research.pilot_v1.verify_capture import verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    with args.archive.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    target = ROOT / "results/publication/pilot_v1_cloud" / digest[:16]
    with zipfile.ZipFile(args.archive) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate archive entries")
        diagnostic_files = {
            "cloud_worker.log",
            "protocol_evidence/cloud_setup_diagnostic.txt",
            "protocol_evidence/publication_cloud_resume.py",
        }
        for name in names:
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name:
                raise ValueError("Unsafe archive path")
            if path.suffix not in (".json", ".jsonl", ".html") and name not in diagnostic_files:
                raise ValueError("Unexpected file type in results archive")
        registered = archive.read("protocol_evidence/registration.json")
        if registered != REGISTRATION.read_bytes():
            raise ValueError("Results belong to a different frozen protocol")
        bad = archive.testzip()
        if bad:
            raise ValueError(f"Corrupt archive member: {bad}")
        target.mkdir(parents=True, exist_ok=True)
        for name in names:
            destination = target.joinpath(*PurePosixPath(name).parts)
            content = archive.read(name)
            if destination.exists():
                if destination.read_bytes() != content:
                    raise ValueError("Refusing to overwrite existing imported evidence")
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open("xb") as handle:
                    handle.write(content)
    receipt = target / "receipt.json"
    if not receipt.exists():
        receipt.write_text(json.dumps({"imported_at": now(), "archive_sha256": digest,
                                       "archive_filename": args.archive.name,
                                       "raw_import_policy": "Never overwrite existing evidence"}, indent=2)+"\n",
                           encoding="utf-8", newline="\n")
    integrity = verify(target)
    if integrity["errors"]:
        raise ValueError("Capture failed consistency checks; no research verdict")
    analyze(target)
    print("Imported report:", target / "REPORT.html")


if __name__ == "__main__":
    main()
