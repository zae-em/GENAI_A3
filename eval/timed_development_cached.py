"""Register, capture and report development probes with explicit, code-resolved clocks."""
import argparse
import hashlib
import json
import math
import sqlite3
import subprocess
from contextlib import closing
from datetime import datetime, timezone

import httpx

from app.core.config import ROOT, Settings
from app.llm.client import LocalTokenizer
from eval.common import read_jsonl, sha
from eval.memory_gate import (
    MODELS,
    accepted_items,
    call_summary,
    export_calls,
    item_hash,
    observations,
    selection,
)
from eval.run_memory_development import run
from eval.timed_probe_cached import answer, messages

STUDY = ROOT / "data/memory_development_v3/study.json"
OUT = ROOT / "results/a4_memory_v3"
DATABASE = ROOT / "runtime/a4-memory-v3.db"
FILES = ["eval/timed_development_cached.py", "eval/timed_probe_cached.py", "eval/timed_probe.py", "eval/run_memory_development.py",
         "eval/memory_gate.py", "app/llm/prompts/probe_timed_v2.md", "data/dev/memory.jsonl"]


def model_digests():
    response = httpx.get(Settings().model_url+"/api/tags", timeout=20)
    response.raise_for_status()
    available = {row["name"].split(":")[0]: row["digest"] for row in response.json()["models"]}
    return {name: available["anchor-"+name] for name in MODELS}


def prepare():
    if STUDY.exists() or any(OUT.glob("dev_*_full_history.jsonl")):
        raise SystemExit("Timed development is already registered. Preserve its configuration and observations.")
    accepted = accepted_items()
    candidates = read_jsonl(ROOT / "data/dev/memory.jsonl")
    sizes = {}
    for model in MODELS:
        tokenizer = LocalTokenizer(str(ROOT / "models" / model / "tokenizer"),
                                   "official_chat" if model == "qwen" else "plain_roles")
        sizes[model] = max(tokenizer.chat_count(messages(item["history"], "", probe, 1)[0])
                           for item in candidates for probe in item["probes"])
    required = max(sizes.values()) + 1024 + 64
    context = 2 ** math.ceil(math.log2(required))
    value = {"registered_at": datetime.now(timezone.utc).isoformat(), "version": "timed_development_cached_v3",
             "purpose": "Check full-history language understanding with source clocks present; development only",
             "row_context_schema": "timed_v2",
             "request_layout": "Stable source clocks and history first; question-specific clock facts beside the final question",
             "prior_attempt": "results/a4_memory_v2/capture_cancelled.json",
             "context_window": context, "context_rule": "Next power of two covering the largest candidate development request plus the planned summary budget and client reserve",
             "maximum_input_tokens": sizes, "planned_summary_budget": 1024, "client_reserve": 64,
             "model_timeout_seconds": 1200, "max_output_tokens": 32, "temperature": 0, "seed": 1,
             "model_digests": model_digests(), "files": {name: sha(ROOT / name) for name in FILES},
             "registered_items": {item["id"]: item_hash(item) for item in candidates},
             "initial_accepted_items": [item["id"] for item in accepted],
             "generation_requires_actual_acceptance": True, "test_data": False,
             "legacy_comparison": "Historical captures omitted source timestamps and used a shorter request timeout. The new run changes time representation, context capacity and transport deadline; no causal prompt-effect claim is supported.",
             "clock_method": "The model receives every source timestamp and code-resolved status of literal today/next-N-days periods. The code never reads a gold label to construct the request."}
    STUDY.parent.mkdir(parents=True, exist_ok=True)
    STUDY.write_text(json.dumps(value, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(value, indent=2))


def verify():
    value = json.loads(STUDY.read_text(encoding="utf-8"))
    for name, digest in {STUDY.relative_to(ROOT).as_posix(): sha(STUDY), **value["files"]}.items():
        blob = subprocess.check_output(["git", "show", "HEAD:"+name], cwd=ROOT)
        if sha(ROOT / name) != digest or hashlib.sha256(blob).hexdigest() != digest:
            raise ValueError("Commit the registered timed inputs and source unchanged before capture: "+name)
    for item in accepted_items():
        if value["registered_items"].get(item["id"]) != item_hash(item):
            raise ValueError("An accepted development version differs from the registered candidate source")
    return value


def report():
    value = verify()
    result = selection(accepted_items(), OUT)
    for model in MODELS:
        rows = observations(accepted_items(), model, OUT / f"dev_{model}_full_history.jsonl")
        if any(row.get("study_sha256") != sha(STUDY) or row.get("context_version") != "timed_v2" for row in rows):
            raise ValueError("Timed observations belong to another context version")
    if DATABASE.exists():
        export_calls(OUT / "model_calls.json", DATABASE)
    if (OUT / "model_calls.json").exists():
        result["call_timings"] = call_summary(OUT / "model_calls.json")
    result.update(version=value["version"], study_sha256=sha(STUDY), checked_at=datetime.now(timezone.utc).isoformat(),
                  legacy_scores_not_used_for_selection=True, context_window=value["context_window"])
    OUT.mkdir(exist_ok=True)
    (OUT / "development_progress.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "run", "report"))
    parser.add_argument("--model", choices=MODELS)
    args = parser.parse_args()
    if args.operation == "prepare":
        prepare()
        return
    if args.operation == "report":
        report()
        return
    if not args.model:
        parser.error("run requires --model")
    value = verify()
    if model_digests() != value["model_digests"]:
        raise SystemExit("Installed model digests differ from the registered candidates")
    (ROOT / "runtime").mkdir(exist_ok=True)
    with closing(sqlite3.connect(ROOT / "runtime/memory-development-runner.lock.db", timeout=0)) as lock:
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            raise SystemExit("Another development runner is active") from exc
        run(args.model, answer_function=answer, output_directory=OUT,
            settings_overrides={"context_window": value["context_window"],
                                "model_timeout_seconds": value["model_timeout_seconds"],
                                "database_url": f"sqlite:///{DATABASE.as_posix()}"},
            study_sha256=sha(STUDY))
    report()


if __name__ == "__main__":
    main()
