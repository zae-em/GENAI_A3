import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from app.core.clock import Clock
from app.core.config import ROOT, get_settings
from app.llm.client import ModelClient
from app.models.db import factory, make_engine
from app.review.records import effective_verdicts


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def git(*arguments):
    return subprocess.check_output(["git", *arguments], cwd=ROOT, text=True).strip()

def check_reviews(items, records, protocol):
    errors = []
    records = effective_verdicts(records, protocol.get("review_round"))
    team_mode = protocol.get("label_review_mode") == "student_team"
    team_members = set(protocol.get("label_review_members", []))
    reader = protocol.get("independent_reader")
    for item in items:
        item_hash = hashlib.sha256(json.dumps(item, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        accepted = [r for r in records if r.get("item_id") == item["id"] and r.get("accepted")
                    and r.get("item_sha256") == item_hash]
        student = [r for r in accepted if r.get("role") == "student" and r.get("reviewer")
                   and (not team_mode or r["reviewer"] in team_members)]
        if not student:
            errors.append(f"{item['id']}: student acceptance missing")
        if not item.get("fictional"):
            errors.append(f"{item['id']}: fictional-data declaration missing")
        units = set(item.get("review_units", [item["id"]]))
        if student and not units.issubset(set(student[-1].get("checked_units", []))):
            errors.append(f"{item['id']}: not every instruction/probe was checked")
        if item["language"] in {"ur", "ru"}:
            independent = student if team_mode else [r for r in accepted if r.get("role") == "independent_reader" and r.get("reviewer") == reader
                           and reader and r.get("reviewer") not in {s.get("reviewer") for s in student}]
            if not independent:
                errors.append(f"{item['id']}: " + ("student language check missing" if team_mode else "agreed independent reader check missing"))
            else:
                record = independent[-1]
                checks = record.get("language_checks", {})
                if not all(checks.get(k) for k in ["meaning_equivalent", "negation_correct", "time_limit_correct", "value_correct"]):
                    errors.append(f"{item['id']}: language checks incomplete")
                if checks.get("natural_wording") not in [1, 2, 3] or not units.issubset(set(record.get("checked_units", []))):
                    errors.append(f"{item['id']}: per-unit language review incomplete")
    return errors

def dataset(path, development=False):
    path = Path(path).resolve()
    items = read_jsonl(path)
    if len({x["id"] for x in items}) != len(items):
        raise ValueError("Duplicate item identifiers")
    if development:
        if any(x["split"] != "dev" for x in items):
            raise ValueError("Development mode refuses held-out test items")
        return items, {"status": "development_only", "sha256": sha(path), "accepted_labels": False}
    manifest_path = ROOT / "data" / "freeze.json"
    if not manifest_path.exists():
        raise ValueError("Final evaluation refused: checked test sets have not been frozen")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    committed_manifest = subprocess.check_output(["git", "show", "HEAD:data/freeze.json"], cwd=ROOT)
    if hashlib.sha256(committed_manifest).hexdigest() != sha(manifest_path):
        raise ValueError("The freeze manifest must be committed before final runs")
    relative = path.relative_to(ROOT).as_posix()
    if relative not in manifest["files"] or sha(path) != manifest["files"][relative]:
        raise ValueError("Dataset is not in the frozen manifest, or its hash changed")
    for filename, expected in manifest["files"].items():
        if sha(ROOT / filename) != expected:
            raise ValueError(f"Frozen input changed: {filename}")
        # Git text output can normalize its final newline; compare Git blob bytes via a direct subprocess.
        blob = subprocess.check_output(["git", "show", f"HEAD:{filename}"], cwd=ROOT)
        if hashlib.sha256(blob).hexdigest() != expected:
            raise ValueError(f"Frozen input must be committed without changes: {filename}")
    if any(x["split"] != "test" for x in items):
        raise ValueError("Final evaluation refuses development items")
    return items, manifest | {"git_head": git("rev-parse", "HEAD")}

def runtime():
    settings = get_settings()
    sessions = factory(make_engine(settings.database_url))
    return settings, sessions, Clock(), ModelClient(settings, sessions, Clock())

def arguments(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--data", required=True)
    parser.add_argument("--development", action="store_true")
    parser.add_argument("--out", required=True)
    return parser

def save(out, summary, rows, manifest, settings):
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    result = {"generated_at": datetime.now(timezone.utc).isoformat(), "dataset": manifest,
        "model": settings.model, "quantization": settings.quantization, "runtime": settings.runtime,
        "summary": summary, "rows": rows}
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
