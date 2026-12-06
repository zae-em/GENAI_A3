"""Run or resume the original, human-reviewed memory pilot after its development gate."""
import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
from contextlib import closing
from functools import partial
from pathlib import Path
from statistics import mean, stdev
from tempfile import NamedTemporaryFile
from types import SimpleNamespace

import httpx

from app.core.clock import Clock
from app.core.config import ROOT, Settings
from app.llm.client import ModelClient
from app.memory import ledger
from app.memory.compactor import compact_text
from app.models.db import Base, factory, make_engine
from eval.common import dataset, sha
from eval.memory_gate import DIRECTORY, LANGUAGES, accepted_items, item_hash, selection
from eval.run_pilot import analyse, answer, extracted_rules
from scripts.check_memory_scenarios import validate_scenarios


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def checked_blob(relative):
    committed = subprocess.check_output(["git", "show", f"HEAD:{relative}"], cwd=ROOT)
    digest = sha(ROOT / relative)
    if hashlib.sha256(committed).hexdigest() != digest:
        raise ValueError(f"Commit research inputs before running: {relative}")
    return digest


def validate_design(items, protocol, dev):
    if not protocol.get("approved_by_students") or not protocol.get("delta_chosen_by"):
        raise ValueError("Original protocol requires actual student approval and a pre-pilot effect threshold")
    if (protocol["summary_seeds"] != [1, 2, 3] or protocol["conditions"] != ["M0", "M1", "M2"]
            or protocol["summary_temperature"] != 0.7 or protocol["extraction_and_probe_temperature"] != 0
            or protocol["memory_budget_tokens"] != 1024 or protocol["keep_last_turns"] != 4
            or protocol["pilot_scenarios"] != 20 or set(protocol["languages"]) != set(LANGUAGES)
            or protocol["bootstrap_resamples"] != 10000 or protocol["smallest_worthwhile_difference"] != 0.1):
        raise ValueError("Frozen settings differ from the original student-selected plan")
    groups = {(i["scenario_id"], i["language"]) for i in items}
    scenarios = {s for s, _ in groups}
    if (len(scenarios) != protocol["pilot_scenarios"] or len(groups) != len(items)
            or groups != {(s, lang) for s in scenarios for lang in LANGUAGES}
            or scenarios.intersection(i["scenario_id"] for i in dev)):
        raise ValueError("Need twenty held-out scenarios matched across all three languages")
    for item in items:
        if (item["split"] != "test" or item["component"] != "memory" or not item["fictional"]
                or len(item["probes"]) != 9 or len({p["id"] for p in item["probes"]}) != 9):
            raise ValueError(f"{item['id']}: expected a held-out fictional memory item with nine unique probes")
        for probe in item["probes"]:
            options = [o["id"] for o in probe["options"]]
            if len(options) not in (2, 3) or len(set(options)) != len(options) or probe["answer"] not in options:
                raise ValueError(f"{item['id']}/{probe['id']}: invalid frozen choice key")


def confirmed_protocol():
    evidence = json.loads((DIRECTORY / "final_review_sync.json").read_text(encoding="utf-8"))
    proposal = json.loads((ROOT / "data/final_closeout/protocol_proposed.json").read_text(encoding="utf-8"))
    decisions = evidence.get("protocol_decisions", {})
    if (evidence.get("both_confirm_original_plan") is not True
            or evidence.get("protocol_source_sha256") != item_hash(proposal)
            or set(decisions) != {"23i-0684", "23i-0526"}
            or any(d.get("data") != {"own_work": True, "plan": "original_plan"}
                   or d.get("cloud_event_id") not in evidence.get("event_fingerprints", {}) for d in decisions.values())):
        raise ValueError("Original plan needs both students' source-matching decisions")
    return {"review_round": evidence["round_id"], "source_sha256": evidence["protocol_source_sha256"],
            "decisions": decisions}


def model_configuration(candidate, protocol):
    settings = Settings(
        model=f"anchor-{candidate}", tokenizer_path=str(ROOT / "models" / candidate / "tokenizer"),
        prompt_format="official_chat" if candidate == "qwen" else "plain_roles",
        tool_mode="native" if candidate == "qwen" else "json",
        database_url=f"sqlite:///{(ROOT / 'runtime/a4-memory-pilot-calls.db').as_posix()}",
        memory_budget=protocol["memory_budget_tokens"], keep_last_turns=protocol["keep_last_turns"],
    )
    if settings.runtime != "ollama":
        raise ValueError("The approved assets and adapters require the local Ollama runtime")
    reference = json.loads((ROOT / "results/a4/environment.json").read_text(encoding="utf-8"))
    expected = next(m for m in reference["models"] if m["name"] == settings.model + ":latest")
    with httpx.Client(base_url=settings.model_url, timeout=10) as client:
        tags = client.get("/api/tags").raise_for_status().json()["models"]
        version = client.get("/api/version").raise_for_status().json()["version"]
    actual = next((m for m in tags if m["name"] == expected["name"]), None)
    if not actual or actual["digest"] != expected["digest"] or settings.quantization != "Q4_K_M":
        raise ValueError("Installed model digest or quantization differs from the approved asset")
    downloads = json.loads((ROOT / "results/model_downloads.json").read_text(encoding="utf-8"))
    tokenizer = {}
    for asset in downloads["models"][candidate]["files"]:
        relative = asset["file"].replace("\\", "/")
        if "/tokenizer/" in relative:
            tokenizer[relative] = sha(ROOT / relative)
            if tokenizer[relative] != asset["sha256"]:
                raise ValueError(f"Tokenizer differs from the documented asset: {relative}")
    return settings, {"model": actual["name"], "digest": actual["digest"], "runtime_version": version,
                      "tokenizer": tokenizer, "context_window": settings.context_window, "seed": settings.seed,
                      "tool_mode": settings.tool_mode, "prompt_format": settings.prompt_format,
                      "max_output_tokens": settings.max_output_tokens, "timeout_seconds": settings.model_timeout_seconds}


class Journal:
    """Commit each expensive result once. An interrupted operation rolls back on process exit."""

    def __init__(self, connection, identity):
        self.db = connection
        self.db.execute("CREATE TABLE IF NOT EXISTS record (key TEXT PRIMARY KEY, result TEXT NOT NULL)")
        saved = self.once(["run"], lambda: identity)
        if saved != identity:
            raise ValueError("Checkpoint belongs to different inputs, source or model settings")

    def once(self, key, operation):
        key = encode(key)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT result FROM record WHERE key=?", (key,)).fetchone()
            if row:
                return json.loads(row[0])
            result = operation()
            self.db.execute("INSERT INTO record(key,result) VALUES(?,?)", (key, encode(result)))
            return result

    def records(self, stage):
        return [json.loads(result) for key, result in self.db.execute("SELECT key,result FROM record ORDER BY key")
                if json.loads(key)[0] == stage]


def measure(operation):
    # A real model/validation failure is a result. Never retry a recorded failure on the test set.
    try:
        return {"value": operation(), "error": None}
    except (ValueError, RuntimeError, KeyError) as exc:
        return {"value": None, "error": type(exc).__name__}


def capture_rules(item, client):
    rules, errors = extracted_rules(item, client)
    return {"rules": [vars(r) for r in rules], "validation_errors": errors}


def memory_for_probe(client, condition, compacted, rules, timestamp, budget):
    if condition == "M0":
        return ""
    memory = "CONVERSATION SUMMARY\n" + compacted["text"]
    if condition == "M2":
        memory = "INSTRUCTION LEDGER\n" + ledger.render(rules, timestamp) + "\n" + memory
    if client.tokenizer.count(memory) > budget:
        raise ValueError("Budget exceeded at probe timestamp")
    return memory


def observation(item, probe, client, settings, recent, condition, seed, compacted, prep_error, rules, errors):
    error = prep_error
    predicted, order = None, None
    if error is None:
        def ask():
            memory = memory_for_probe(client, condition, compacted, rules, probe["timestamp"], settings.memory_budget)
            history = item["history"] if condition == "M0" else recent
            return answer(client, history, memory, probe, item["language"], seed)
        measured = measure(ask)
        error = measured["error"]
        if not error:
            predicted, order = measured["value"]
    return {"id": probe["id"], "item_id": item["id"], "scenario_id": item["scenario_id"],
            "language": item["language"], "condition": condition, "seed": seed, "gold": probe["answer"],
            "predicted": predicted, "correct": error is None and predicted == probe["answer"],
            "error": error, "source": probe["question"], "option_order": order,
            "failure_type": probe["failure_type"], "cap_hit": compacted["cap_hit"] if compacted else False,
            "extraction_errors": errors}


def run_item(item, client, settings, journal):
    keep = settings.keep_last_turns * 2
    older, recent = item["history"][:-keep], item["history"][-keep:]
    rules, extraction_errors = [], []
    for condition in ("M0", "M1", "M2"):
        ledger_error = None
        if condition == "M2":
            capture = journal.once(["ledger", item["id"]], partial(measure, partial(capture_rules, item, client)))
            ledger_error = capture["error"]
            if not ledger_error:
                rules = [SimpleNamespace(**r) for r in capture["value"]["rules"]]
                extraction_errors = capture["value"]["validation_errors"]
        for seed in ([1] if condition == "M0" else [1, 2, 3]):
            prefix = [item["id"], condition, seed]
            compacted, prep_error = None, ledger_error
            if condition != "M0" and not prep_error:
                rendered = ledger.render(rules, item["compaction_timestamp"]) if condition == "M2" else ""
                summarise = partial(compact_text, client, older, rendered, mode=condition,
                                    budget=settings.memory_budget, seed=seed)
                measured = journal.once(["summary", *prefix], partial(measure, summarise))
                compacted, prep_error = measured["value"], measured["error"]
            for probe in item["probes"]:
                observe = partial(observation, item, probe, client, settings, recent, condition, seed,
                                  compacted, prep_error, rules, extraction_errors)
                journal.once(["probe", *prefix, probe["id"]], observe)


def export_once(target, content):
    # Install a fully written file without replacing evidence from an earlier run.
    with NamedTemporaryFile(dir=target.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(content.encode("utf-8"))
        handle.flush()
        os.fsync(handle.fileno())
    try:
        try:
            os.link(temporary, target)
        except FileExistsError:
            if target.read_bytes() != content.encode("utf-8"):
                raise ValueError(f"Refusing to replace different evidence at {target}") from None
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", help="Start or resume; without this flag, verify gates only")
    parser.add_argument("--out", type=Path, default=DIRECTORY / "memory_pilot")
    args = parser.parse_args()
    dev = accepted_items()
    if (ROOT / "results/a4_closeout/legacy_time_context_stop.json").exists():
        raise SystemExit("Held-out pilot blocked: the historical interface omits source clocks. Register and verify a corrected retained-context pilot before use. Timed development alone does not validate summary-only or ledger conditions.")
    gate = selection(dev, DIRECTORY)
    if not gate["selected_model"]:
        raise SystemExit(f"Held-out pilot blocked: {gate['status']}. See python -m eval.memory_gate")
    if not (ROOT / "data/freeze.json").exists():
        raise SystemExit("Held-out pilot blocked: the approved, committed full-study freeze is missing")
    items, manifest = dataset(ROOT / "data/test/memory.jsonl")
    protocol = manifest["protocol"]
    validate_design(items, protocol, dev)
    confirmation = confirmed_protocol()
    candidate = gate["selected_model"]
    settings, configuration = model_configuration(candidate, protocol)
    alignment = validate_scenarios(items, Path(settings.tokenizer_path), settings.prompt_format)
    if alignment["errors"]:
        raise ValueError("Frozen scenario alignment failed: " + "\n".join(alignment["errors"]))
    sources = ["eval/run_memory_pilot.py", "eval/run_pilot.py", "eval/common.py", "eval/stats.py", "eval/metrics.py",
               "eval/memory_gate.py", "eval/run_memory_development.py", "app/core/config.py", "app/core/clock.py",
               "app/llm/client.py", "app/memory/ledger.py", "app/memory/extractor.py", "app/memory/compactor.py",
               "app/memory/scope.py", "app/models/schemas.py", "app/models/tables.py",
               "scripts/check_memory_scenarios.py", "results/model_downloads.json", "results/a4/environment.json"]
    identity = {"model": configuration, "protocol": protocol, "confirmation": confirmation,
                "full_study_freeze": sha(ROOT / "data/freeze.json"),
                "source_hashes": {name: checked_blob(name) for name in sources}, "selection": gate,
                "development_observations": {m: sha(DIRECTORY / f"dev_{m}_full_history.jsonl") for m in gate["models"]},
                "accepted_development": hashlib.sha256(encode(dev).encode()).hexdigest()}
    if not args.run:
        print("Preflight passed. Use --run to start or resume.")
        return
    args.out.mkdir(parents=True, exist_ok=True)
    work = ROOT / "runtime" / ("memory-pilot-" + hashlib.sha256(str(args.out.resolve()).encode()).hexdigest()[:20] + ".db")
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    client = ModelClient(settings, factory(engine), Clock())
    with closing(sqlite3.connect(work, timeout=3)) as db:
        journal = Journal(db, identity)
        for item in sorted(items, key=lambda i: i["id"]):
            run_item(item, client, settings, journal)
            print(f"Checkpointed {item['id']}", flush=True)
        rows = journal.records("probe")
        expected = sum(len(item["probes"]) for item in items) * (1 + 2 * len(protocol["summary_seeds"]))
        if len(rows) != expected:
            raise ValueError("Pilot coverage is incomplete")
        report = analyse(rows, protocol["smallest_worthwhile_difference"])
        generated = [r["value"] for r in journal.records("summary") if r["error"] is None]
        report["summary_budget"] = {
            "generated": len(generated), "cap_hits": sum(r["cap_hit"] for r in generated),
            "cap_hit_rate_of_generated": mean(r["cap_hit"] for r in generated) if generated else None,
            "planned": len(items) * 2 * len(protocol["summary_seeds"]),
        }
        report["per_seed"] = {}
        for language in LANGUAGES:
            for condition in protocol["conditions"]:
                seeds = [1] if condition == "M0" else protocol["summary_seeds"]
                rates = [mean(row["correct"] for row in rows if row["seed"] == seed
                              and row["condition"] == condition and row["language"] == language) for seed in seeds]
                report["per_seed"][f"{language}/{condition}"] = {
                    "seeds": seeds, "rates": rates, "mean": mean(rates), "sd": stdev(rates) if len(rates) > 1 else None}
        for path, content in [
            ("observations.jsonl", "".join(encode(row) + "\n" for row in rows)),
            ("experiment.json", json.dumps(identity, indent=2, ensure_ascii=False) + "\n"),
            ("analysis.json", json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n"),
            ("scenario_checks.json", json.dumps(alignment, indent=2, ensure_ascii=False, allow_nan=False) + "\n"),
            ("preparations.jsonl", "".join(encode({"key": json.loads(key), **json.loads(value)}) + "\n"
                    for key, value in db.execute("SELECT key,result FROM record ORDER BY key")
                    if json.loads(key)[0] in {"summary", "ledger"})),
        ]:
            export_once(args.out / path, content)
    print(f"Wrote {len(rows)} observations and the analysis to {args.out}")


if __name__ == "__main__":
    main()
