"""Check staged bytes and Git blobs against this project's real local secrets."""
import argparse
import json
import re
import sqlite3
import subprocess
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

from dotenv import dotenv_values

from app.core.config import ROOT


def git(*args, input=None):
    return subprocess.check_output(["git", *args], cwd=ROOT, input=input)


def local_secrets():
    values = {value for key, value in dotenv_values(ROOT / ".env").items()
              if value and len(value) >= 12 and re.search(r"(KEY|TOKEN|PASSWORD|SECRET)$", key)}
    def visit(value, sensitive=False):
        if isinstance(value, dict):
            for key, child in value.items():
                visit(child, sensitive or bool(re.search(r"(^|_)(keys?|code|secret|token|credential|password)(_|$)", key, re.I)))
        elif isinstance(value, list):
            for child in value:
                visit(child, sensitive)
        elif isinstance(value, str):
            if sensitive and len(value) >= 12 and not re.fullmatch(r"[a-f0-9]{64}", value):
                values.add(value)
            if value.startswith("https://"):
                for key, candidates in parse_qs(urlsplit(value).query).items():
                    if key in {"k", "key", "access_key", "token"}:
                        values.update(v for v in candidates if len(v) >= 12)
    for filename in ("review_links.json", "cloud_review_access.json", "a4_demo_access.json", "final_review_access.json"):
        file = ROOT / "private" / filename
        if file.exists():
            visit(json.loads(file.read_text(encoding="utf-8")))
    for file in (ROOT / "private/google").glob("*.json"):
        visit(json.loads(file.read_text(encoding="utf-8")))
    database = ROOT / "runtime/anchor.db"
    if database.exists():
        with sqlite3.connect(f"file:{database.as_posix()}?mode=ro", uri=True) as connection:
            values.update(row[0] for row in connection.execute("select topic from notification_subscriptions") if row[0])
    return [value.encode() for value in values]


def check(history=False):
    secrets = local_secrets()
    failures = []
    names = [s.decode() for s in git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").split(b"\0") if s]
    for name in names:
        if name.split("/")[0] in {".env", "private", "runtime", "models", ".venv", "cloud-review"}:
            failures.append({"path": name, "reason": "prohibited release path"})
        staged_bytes = git("show", ":"+name)
        if any(value in staged_bytes for value in secrets):
            failures.append({"path": name, "reason": "actual local secret detected"})
    blob_count = 0
    if history:
        objects = list(dict.fromkeys(line.split(b" ", 1)[0] for line in git("rev-list", "--objects", "--all").splitlines()))
        checked = git("cat-file", "--batch-check=%(objectname) %(objecttype)", input=b"\n".join(objects)+b"\n")
        blobs = [line.split()[0] for line in checked.splitlines() if line.endswith(b" blob")]
        content = git("cat-file", "--batch", input=b"\n".join(blobs)+b"\n")
        offset = 0
        for _ in blobs:
            end = content.index(b"\n", offset)
            identifier, kind, size = content[offset:end].split()
            size = int(size)
            data = content[end+1:end+1+size]
            if kind != b"blob" or len(data) != size:
                raise ValueError("Unexpected Git batch output")
            if any(secret in data for secret in secrets):
                failures.append({"git_blob": identifier.decode(), "reason": "actual local secret detected"})
            offset = end+size+2
            blob_count += 1
    result = {"checked_at": datetime.now(timezone.utc).isoformat(), "staged_files": len(names),
              "history_blobs": blob_count, "known_local_secrets_checked": len(secrets),
              "passed": not failures, "failures": failures,
              "scope": "Known project environment and private review/demo credentials; no claim of detecting every possible unknown secret"}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", action="store_true")
    args = parser.parse_args()
    result = check(history=args.history)
    (ROOT / "results/a4/secret_scan.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
