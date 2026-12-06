"""Capture only newly accepted component items and trace exact reuse of the original capture."""
import argparse
import json
import os
import random
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone

from app.agent.loop import Agent
from app.core.clock import Clock
from app.core.config import ROOT, Settings
from app.llm.client import ModelClient
from app.memory.compactor import Compactor
from app.models.db import Base, factory, make_engine
from app.review.records import item_hash
from eval.common import read_jsonl, sha
from eval.expanded_evidence import DATA, OUT, verify_expanded
from eval.run_reviewed import agent_row, extraction_row, fold, logical_id


def run(max_new, code_only=False):
    manifest = verify_expanded(require_runner=True)
    digest, cfg = sha(DATA / "freeze.json"), manifest["config"]
    items = {i["id"]: i for component in ("extraction", "agent")
             for i in read_jsonl(DATA / f"test/{component}.jsonl")}
    original_path = ROOT / "results/a4/reviewed_rows.jsonl"
    original_rows = read_jsonl(original_path)
    original = {(r["id"], r["variant"]): r for r in original_rows}
    expected = {(i["id"], v) for i in items.values() for v in cfg[i["component"]+"_alternatives"]}
    OUT.mkdir(exist_ok=True)
    path = OUT / "reviewed_rows.jsonl"
    if not path.exists():
        reused = []
        for row in original_rows:
            if row["id"] not in items:
                continue
            if item_hash(items[row["id"]]) != row["item_sha256"]:
                raise ValueError("A previously observed item changed")
            reused.append(row | {"freeze_sha256": digest, "observation_origin": {
                "kind": "exact_original_capture_reuse", "path": original_path.relative_to(ROOT).as_posix(),
                "capture_sha256": sha(original_path), "original_row_sha256": item_hash(row),
                "original_freeze_sha256": row["freeze_sha256"]}})
        temporary = path.with_suffix(".tmp")
        temporary.write_text("".join(json.dumps(r, ensure_ascii=False)+"\n" for r in reused), encoding="utf-8")
        temporary.replace(path)
    rows = read_jsonl(path)
    done = set()
    for row in rows:
        key = (row["id"], row["variant"])
        if key in done or key not in expected or row["freeze_sha256"] != digest or row["item_sha256"] != item_hash(items[row["id"]]):
            raise ValueError("Unexpected, changed or repeated expanded observation")
        origin = row["observation_origin"]
        if key in original and origin["kind"] != "exact_original_capture_reuse":
            raise ValueError("A completed original result must retain its exact captured observation")
        if origin["kind"] == "exact_original_capture_reuse":
            old = original[key]
            canonical = dict(row)
            canonical.pop("observation_origin")
            canonical["freeze_sha256"] = origin["original_freeze_sha256"]
            if canonical != old or origin["original_row_sha256"] != item_hash(old) or origin["capture_sha256"] != sha(original_path):
                raise ValueError("Reused observation differs from its immutable source")
        elif origin["kind"] not in {"new_inference", "code_baseline"}:
            raise ValueError("Unknown capture origin")
        if origin["kind"] == "code_baseline" and row["variant"] != "E0":
            raise ValueError("Only the keyword baseline is a code-only observation")
        done.add(key)
    tasks = [(items[identifier], variant) for identifier, variant in sorted(expected-done)]
    if code_only:
        tasks = [(item, variant) for item, variant in tasks if variant == "E0"]
    random.Random(cfg["generation_seed"]).shuffle(tasks)
    client, agent = None, None
    if max_new != 0 and any(variant != "E0" for _item, variant in tasks):
        settings = Settings(model=cfg["model"], context_window=cfg["context_window"],
                            max_output_tokens=cfg["max_output_tokens"], seed=cfg["generation_seed"],
                            tool_mode=cfg["agent_mode"], prompt_format="official_chat",
                            database_url=f"sqlite:///{(ROOT / 'runtime/a4-expanded.db').as_posix()}")
        engine = make_engine(settings.database_url)
        Base.metadata.create_all(engine)
        clock = Clock()
        client = ModelClient(settings, factory(engine), clock)
        agent = Agent(client, settings, Compactor(client, settings, clock), clock)
    metadata = {"freeze_sha256": digest, "runner_freeze_sha256": sha(DATA / "runner_freeze.json"),
                "started_or_resumed_at": datetime.now(timezone.utc).isoformat(),
                "completed": len(done), "remaining": len(tasks), "expected": len(expected),
                "reused": sum(r["observation_origin"]["kind"] == "exact_original_capture_reuse" for r in rows),
                "original_results_changed": False, "external_actions_executed": False}
    (OUT / "run_metadata.json").write_text(json.dumps(metadata, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(metadata), flush=True)
    for index, (item, variant) in enumerate(tasks):
        if max_new is not None and index >= max_new:
            break
        started = time.perf_counter()
        details = extraction_row(item, variant, client) if item["component"] == "extraction" else agent_row(item, variant, agent)
        row = {"component": item["component"], "id": item["id"], "logical_id": logical_id(item),
               "language": item["language"], "split": item["split"], "variant": variant, "fold": fold(item, cfg["folds"]),
               "freeze_sha256": digest, "item_sha256": item_hash(item),
               "completed_at": datetime.now(timezone.utc).isoformat(), "latency_ms": (time.perf_counter()-started)*1000,
               "observation_origin": {"kind": "code_baseline" if variant == "E0" else "new_inference"}, **details}
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False, allow_nan=False)+"\n")
            handle.flush()
            os.fsync(handle.fileno())
        print(json.dumps({"completed_new": index+1, "id": item["id"], "variant": variant, "error": row["error"]}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-new", type=int)
    parser.add_argument("--code-only", action="store_true", help="Evaluate only the deterministic keyword baseline")
    args = parser.parse_args()
    if args.max_new is not None and args.max_new < 0:
        parser.error("--max-new must be nonnegative")
    (ROOT / "runtime").mkdir(exist_ok=True)
    with closing(sqlite3.connect(ROOT / "runtime/expanded-runner.lock.db", timeout=0)) as lock:
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            raise SystemExit("Another expanded runner is active") from exc
        run(args.max_new, args.code_only)


if __name__ == "__main__":
    main()
