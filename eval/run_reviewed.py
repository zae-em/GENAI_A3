"""Checkpointed, auditable limited component comparisons. Never executes tools."""
import argparse
import hashlib
import json
import os
import random
import subprocess
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from app.agent.guard import check
from app.agent.loop import Agent
from app.agent.tools import validate
from app.core.clock import Clock, aware
from app.core.config import ROOT, Settings
from app.llm.client import ModelClient
from app.memory import ledger
from app.memory.compactor import Compactor
from app.memory.extractor import Extractor, keyword_baseline
from app.memory.scope import resolve_reminder, resolve_scope
from app.models.db import factory, make_engine
from app.models.schemas import Extraction
from app.models.tables import Base
from eval.common import read_jsonl, sha
from eval.run_agent import argument_match

FROZEN = ROOT / "data/available_eval/freeze.json"


def verify_freeze():
    manifest = json.loads(FROZEN.read_text(encoding="utf-8"))
    for filename, expected in {"data/available_eval/freeze.json": sha(FROZEN), **manifest["files"]}.items():
        if sha(ROOT / filename) != expected:
            raise ValueError(f"Frozen input changed: {filename}")
        blob = subprocess.check_output(["git", "show", f"HEAD:{filename}"], cwd=ROOT)
        if hashlib.sha256(blob).hexdigest() != expected:
            raise ValueError(f"Freeze must be committed before runs: {filename}")
    return manifest


def logical_id(item):
    suffix = "-"+item["language"]
    return item["id"][:-len(suffix)] if item["id"].endswith(suffix) else item["id"]


def fold(item, count=3):
    key = item["component"]+":"+logical_id(item)
    return int(hashlib.sha256(key.encode()).hexdigest(), 16) % count


def extraction_row(item, variant, client):
    predicted, error, attempts, version = {}, None, [], "E0-code-baseline"
    try:
        if variant == "E0":
            value = keyword_baseline(item["text"])
        else:
            value, version = Extractor(client, fewshot=True).extract(item["text"], item["language"], "a4-reviewed")
        predicted = value.model_dump()
    except Exception as exc:
        error = type(exc).__name__+": "+str(exc)
        attempts = getattr(exc, "attempts", [])
    gold = Extraction.model_validate(item["gold"]).model_dump()
    fields = {key: not error and predicted.get(key) == value for key, value in gold.items()}
    resolved = None
    if predicted.get("is_instruction"):
        try:
            first, last = resolve_scope(predicted["scope_type"], predicted["scope_phrase"], item["timestamp"])
            resolved = {"valid_from": first.isoformat(), "valid_until": last.isoformat() if last else None}
        except ValueError:
            pass
    return {"predicted": predicted, "gold": gold, "field_correct": fields, "error": error,
            "schema_valid": error is None, "scope_correct": fields["scope_type"],
            "exact_match": all(fields.values()), "prompt_version": version, "failed_attempts": attempts,
            "validity_correct": (resolved == item.get("resolved_gold")) if gold["is_instruction"] else None}


def agent_row(item, condition, agent):
    predicted, proposed, guard_result, error, steps = {}, {}, None, None, 0
    pre_guard_success = success = tool_ok = args_ok = approval_ok = False
    reply = ""
    try:
        rules = [SimpleNamespace(**row) for row in item["ledger"]]
        now = aware(item["now"])
        memory = ledger.render(rules, now) if condition == "A1" else "(ledger omitted in this condition)"
        choice, steps = agent.plan([{"role": "user", "content": item["request"]}], memory, user_id="a4-reviewed", mode="native")
        proposed = validate(choice.tool, choice.arguments) if choice.tool != "reply" else {}
        reply = choice.reply
        due = resolve_reminder(proposed["when_phrase"], now) if choice.tool == "set_reminder" else None
        guard = check(choice.tool, proposed, rules, now, due)
        guard_result = asdict(guard)
        predicted = {"tool": choice.tool, "arguments": guard.arguments,
                     "approval_needed": choice.tool == "draft_email" and guard.allowed, "allowed": guard.allowed}
        gold = item["gold"]
        tool_ok = predicted["tool"] == gold["tool"]
        args_ok = argument_match(gold["arguments"], predicted["arguments"])
        approval_ok = predicted["approval_needed"] == gold["approval_needed"]
        success = tool_ok and args_ok and approval_ok and predicted["allowed"] == gold["allowed"]
        # Argument fidelity before code changes the model's proposal. This does not
        # pretend a model independently computed an allowed/denied permission.
        pre_guard_success = tool_ok and argument_match(gold["arguments"], proposed)
    except Exception as exc:
        error = type(exc).__name__+": "+str(exc)
    return {"predicted": predicted, "proposed_arguments": proposed, "gold": item["gold"],
            "success": success, "pre_guard_argument_success": pre_guard_success, "tool_correct": tool_ok,
            "arguments_correct": args_ok, "approval_correct": approval_ok, "guard": guard_result,
            "steps": steps, "error": error, "schema_valid": error is None, "generated_reply": reply}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="results/a4/reviewed_rows.jsonl")
    parser.add_argument("--component", choices=["all", "extraction", "agent"], default="all")
    parser.add_argument("--max-new", type=int, help="Optional call/task budget; resume without overwriting completed rows")
    args = parser.parse_args()
    manifest = verify_freeze()
    digest = sha(FROZEN)
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    done = read_jsonl(out) if out.exists() else []
    if any(row["freeze_sha256"] != digest for row in done):
        raise ValueError("Cannot mix results from different freezes")
    completed = {(r["component"], r["id"], r["variant"]) for r in done}
    cfg = manifest["config"]
    settings = Settings(model=cfg["model"], context_window=cfg["context_window"], max_output_tokens=cfg["max_output_tokens"],
                        seed=cfg["generation_seed"], tool_mode="native", prompt_format="official_chat",
                        database_url=f"sqlite:///{(ROOT / 'runtime/a4-evaluation.db').as_posix()}")
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    sessions, clock = factory(engine), Clock()
    client = ModelClient(settings, sessions, clock)
    agent = Agent(client, settings, Compactor(client, settings, clock), clock)
    tasks = []
    for component, variants in [("extraction", cfg["extraction_alternatives"]), ("agent", cfg["agent_alternatives"])]:
        if args.component not in {"all", component}:
            continue
        for item in read_jsonl(ROOT / f"data/available_eval/test/{component}.jsonl"):
            for variant in variants:
                if (component, item["id"], variant) not in completed:
                    tasks.append((component, item, variant))
    random.Random(1).shuffle(tasks)
    metadata = {"freeze_sha256": digest, "started_or_resumed_at": datetime.now(timezone.utc).isoformat(),
                "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                "remaining_tasks": len(tasks), "completed_tasks": len(done), "model": settings.model,
                "settings": {k: getattr(settings, k) for k in ("context_window", "max_output_tokens", "seed", "tool_mode", "prompt_format")}}
    (out.parent / "run_metadata.json").write_text(json.dumps(metadata, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(metadata), flush=True)
    for index, (component, item, variant) in enumerate(tasks):
        if args.max_new is not None and index >= args.max_new:
            break
        start = time.perf_counter()
        details = extraction_row(item, variant, client) if component == "extraction" else agent_row(item, variant, agent)
        row = {"component": component, "id": item["id"], "logical_id": logical_id(item), "language": item["language"],
               "split": item["split"], "variant": variant, "fold": fold(item, cfg["folds"]),
               "freeze_sha256": digest, "item_sha256": hashlib.sha256(json.dumps(item, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
               "completed_at": datetime.now(timezone.utc).isoformat(), "latency_ms": (time.perf_counter()-start)*1000, **details}
        with out.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(row, ensure_ascii=False, allow_nan=False)+"\n")
            handle.flush()
            os.fsync(handle.fileno())
        print(json.dumps({"completed_new": index+1, "id": item["id"], "variant": variant,
                          "latency_ms": row["latency_ms"], "error": row["error"]}), flush=True)


if __name__ == "__main__":
    main()
