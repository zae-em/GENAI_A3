"""Package committed source, deliverables and honest evidence without local secrets or assets."""
import hashlib
import json
import sqlite3
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8").strip()


def main():
    if git("status", "--porcelain"):
        raise SystemExit("Commit the reviewed source and evidence before packaging")
    files = git("ls-files", "-z").split("\0")
    files = [name for name in files if name]
    prohibited = {".env", ".git", ".venv", ".verify-venv", "models", "runtime", "private", "dist", "output"}
    secrets = [v for k, v in dotenv_values(ROOT / ".env").items() if k.endswith("KEY") and v and len(v) >= 12]
    review_links = ROOT / "private/review_links.json"
    if review_links.exists():
        secrets.append(json.loads(review_links.read_text(encoding="utf-8"))["access_key"])
    database = ROOT / "runtime/anchor.db"
    if database.is_file():
        with sqlite3.connect(f"file:{database.as_posix()}?mode=ro", uri=True) as con:
            secrets.extend(row[0] for row in con.execute("select topic from notification_subscriptions"))
    entries = []
    for name in files:
        p = Path(name)
        path = (ROOT / p).resolve()
        if p.parts[0] in prohibited or p.suffix in {".db", ".gguf", ".log"} or not path.is_relative_to(ROOT.resolve()):
            raise SystemExit(f"Prohibited release path: {name}")
        data = path.read_bytes()
        if any(secret.encode() in data for secret in secrets):
            raise SystemExit(f"Local secret or private notification route found in tracked file: {name}")
        entries.append({"path": p.as_posix(), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    bundle = dist / "repository.bundle"
    subprocess.run(["git", "bundle", "create", str(bundle), "--all"], cwd=ROOT, check=True, capture_output=True)
    subprocess.run(["git", "bundle", "verify", str(bundle)], cwd=ROOT, check=True, capture_output=True)
    local_head = git("rev-parse", "HEAD")
    remote_refs = git("ls-remote", "--heads", "origin", "main").split()
    remote_head = remote_refs[0] if remote_refs else None
    manifest = {"created_at": datetime.now(timezone.utc).isoformat(), "git_head": local_head,
                "repository": git("remote", "get-url", "origin"), "readiness": "See results/readiness.json; human acceptance remains required",
                "tracked_files": entries, "bundle_sha256": hashlib.sha256(bundle.read_bytes()).hexdigest(),
                "excluded": sorted(prohibited), "verified_remote_head": remote_head,
                "packaged_commit_is_published": remote_head == local_head, "gcr_submission_performed": False}
    archive = dist / "Anchor_Assignment3_Submission.zip"
    prefix = "Anchor_Assignment3/"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for entry in entries:
            z.write(ROOT / entry["path"], prefix+entry["path"])
        z.write(bundle, prefix+"repository.bundle")
        z.writestr(prefix+"PACKAGE_MANIFEST.json", json.dumps(manifest, indent=2)+"\n")
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for entry in entries:
            assert hashlib.sha256(z.read(prefix+entry["path"])).hexdigest() == entry["sha256"]
        assert hashlib.sha256(z.read(prefix+"repository.bundle")).hexdigest() == manifest["bundle_sha256"]
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
    (dist / "Anchor_Assignment3_Submission.sha256").write_text(checksum+"  "+archive.name+"\n", encoding="ascii")
    result = {"archive": str(archive), "bytes": archive.stat().st_size, "sha256": checksum,
              "tracked_file_count": len(entries), "git_head": manifest["git_head"], "zip_crc_and_all_hashes_verified": True,
              "local_secret_scan_passed": True, "git_bundle_verified": True, "fully_submission_ready": False,
              "packaged_commit_is_published": manifest["packaged_commit_is_published"]}
    (dist / "package_verification.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
