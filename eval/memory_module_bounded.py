"""Bilingual development-only memory module using the current two-reviewer subset."""
import argparse
import hashlib
import json
import sqlite3
import subprocess
from contextlib import closing
from datetime import datetime, timezone
from statistics import mean, stdev

from app.core.clock import Clock
from app.core.config import ROOT, Settings
from app.llm.client import LocalTokenizer, ModelClient
from app.models.db import Base, factory, make_engine
from eval.bounded_retained_experiment import collect_item
from eval.captured_client import CapturedClient
from eval.common import read_jsonl, sha
from eval.development_author_format import OUT as BASELINE_OUT
from eval.development_author_format import STUDY as BASELINE_STUDY
from eval.memory_gate import item_hash
from eval.retained_probe import messages
from eval.run_memory_pilot import Journal, encode
from eval.timed_development_cached import model_digests
from eval.timed_probe_cached import messages as baseline_messages

STUDY = ROOT / "data/memory_module_v2/study.json"
OUT = ROOT / "results/a4_modules/memory_bounded"
JOURNAL = ROOT / "runtime/a4-memory-module-bounded.db"
CALLS = ROOT / "runtime/a4-memory-module-bounded-calls.db"
LANGUAGES = ("en", "ur")
DATA = ROOT / "data/available_eval"


def selected_items():
    from eval.run_reviewed import verify_freeze
    verify_freeze()
    items = read_jsonl(DATA / "dev/memory.jsonl")
    shared = set.intersection(*[{i["scenario_id"] for i in items if i["language"] == lang} for lang in LANGUAGES])
    if not shared:
        raise ValueError("No accepted matched development story")
    selected = sorted(shared)[0]
    return sorted([i for i in items if i["scenario_id"] == selected and i["language"] in LANGUAGES], key=lambda i: i["id"])


def source_files():
    paths = [p.relative_to(ROOT).as_posix() for p in (ROOT / "app").rglob("*")
             if p.is_file() and p.suffix in {".py", ".md"}]
    paths += ["eval/memory_module_bounded.py", "eval/bounded_retained_experiment.py",
              "eval/bounded_retained_clock.py", "eval/prompts/summarise_bounded_v1.md",
              "data/memory_module_v1/study.json", "results/a4_modules/memory/development_failure_audit.json",
              "eval/retained_experiment.py", "eval/retained_probe.py",
              "eval/retained_clock.py", "eval/run_memory_pilot.py", "eval/run_pilot.py", "eval/common.py",
              "eval/stats.py", "eval/metrics.py", "eval/captured_client.py", "data/memory_development_v4/study.json",
              "data/available_eval/dev/memory.jsonl", "data/available_eval/freeze.json",
              "data/memory_module_v2/authorization.json", "data/protocol.json", "eval/memory_gate.py",
              "results/a4_memory_v4/dev_qwen_full_history.jsonl", "results/model_downloads.json"]
    return sorted({(ROOT / name).resolve().relative_to(ROOT).as_posix() for name in paths})


def verify_baseline():
    value = json.loads(BASELINE_STUDY.read_text(encoding="utf-8"))
    for name, expected in {BASELINE_STUDY.relative_to(ROOT).as_posix(): sha(BASELINE_STUDY), **value["files"]}.items():
        blob = subprocess.check_output(["git", "show", "HEAD:"+name], cwd=ROOT)
        if sha(ROOT / name) != expected or hashlib.sha256(blob).hexdigest() != expected:
            raise ValueError("Historical baseline source changed: "+name)
    return value


def baseline_rows(items):
    lookup = {i["id"]: i for i in items}
    rows = [r for r in read_jsonl(BASELINE_OUT / "dev_qwen_full_history.jsonl") if r["item_id"] in lookup]
    seen = set()
    expected = {(i["id"], p["id"]) for i in items for p in i["probes"]}
    for row in rows:
        key = row["item_id"], row["probe_id"]
        if key in seen or key not in expected:
            raise ValueError("Unknown or duplicate selected M0 source")
        item = lookup[row["item_id"]]
        probe = next(p for p in item["probes"] if p["id"] == row["probe_id"])
        if (row["item_sha256"] != item_hash(item) or row["language"] != item["language"]
                or row["scenario_id"] != item["scenario_id"] or row["model"] != "anchor-qwen"
                or row["gold"] != probe["answer"] or row["correct"] is not (row["error"] is None and row["predicted"] == probe["answer"])
                or row["stage"] != "development_full_history" or row["context_version"] != "timed_v2"
                or row["study_sha256"] != sha(BASELINE_STUDY)):
            raise ValueError("Selected M0 does not match the accepted source and original request version")
        seen.add(key)
    if seen != expected:
        raise ValueError("Selected accepted M0 prefix is incomplete")
    return rows


def prepare():
    if STUDY.exists() or JOURNAL.exists():
        raise ValueError("Development calibration already registered; preserve it")
    prior = verify_baseline()
    items = selected_items()
    if len(items) != len(LANGUAGES) or any(i["split"] != "dev" for i in items):
        raise ValueError("Expected one accepted development version per language")
    baseline = baseline_rows(items)
    if (len(baseline) != sum(len(i["probes"]) for i in items)
            or any(r["study_sha256"] != sha(BASELINE_STUDY) for r in baseline)):
        raise ValueError("Need the complete identical M0 prefix, including its failures")
    protocol = json.loads((ROOT / "data/protocol.json").read_text(encoding="utf-8"))
    tokenizer = LocalTokenizer(str(ROOT / "models/qwen/tokenizer"))
    for item in items:
        for probe in item["probes"]:
            if messages(item["history"], "", probe) != baseline_messages(item["history"], "", probe, 1):
                raise ValueError("Cannot reuse a changed full-history request")
    cfg = {"model": "anchor-qwen", "runtime": "ollama", "prompt_format": "official_chat", "tool_mode": "native",
           "context_window": prior["context_window"], "model_timeout_seconds": prior["model_timeout_seconds"],
           "memory_budget": protocol["memory_budget_tokens"], "keep_last_turns": protocol["keep_last_turns"],
           "max_output_tokens": Settings().max_output_tokens, "seed": 1}
    value = {"registered_at": datetime.now(timezone.utc).isoformat(), "version": "two_reviewer_bounded_memory_module_v2",
             "purpose": "Bounded development revision after preserved first-summary truncation",
             "supersedes": "data/memory_module_v1/study.json",
             "development_feedback": "results/a4_modules/memory/development_failure_audit.json",
             "summary_bounds": {"entries": 6, "characters_per_entry": 64, "generation_tokens": 512},
             "languages": list(LANGUAGES), "reviewers": ["Muhammad Zaeem", "Muhammad Musa Khan"],
             "selection_rule": "Lexicographically first scenario ID accepted in both English and Urdu in the original Zaeem/Musa freeze; no score-based selection",
             "registered_items": {i["id"]: item_hash(i) for i in items}, "configuration": cfg,
             "model_digest": model_digests()["qwen"], "summary_seeds": protocol["summary_seeds"],
             "summary_temperature": protocol["summary_temperature"], "probe_seed": 1,
             "conditions": protocol["conditions"], "files": {name: sha(ROOT / name) for name in source_files()},
             "baseline_study_sha256": sha(BASELINE_STUDY),
             "reused_m0_rows": {r["item_id"]+"/"+r["probe_id"]: item_hash(r) for r in baseline},
             "tokenizer_files": approved_tokenizers(),
             "maximum_full_history_input_tokens": max(tokenizer.chat_count(messages(i["history"], "", p)[0])
                                                       for i in items for p in i["probes"]),
             "held_out_data": False, "original_model_gate_waived": False,
             "pilot_or_main_study": False, "model_selection": False,
             "limitations": ["One previously inspected development scenario in matched English and Urdu versions; no Roman Urdu memory review in the permitted subset",
                  "Production Qwen candidate, not a model selected as passing the original accuracy gate",
                  "Summary seeds measure generation variation; no scenario-level inferential claim",
                  "Original held-out study remains missing; collection is closed",
                  "Experimental ledger auto-confirms validated AI extraction, without human correction",
                  "Identical complete requests replay their captured response after interruption; latency counts actual calls only",
                  "M0 reuses the identical existing requests, including failures, rather than independent new runs"]}
    STUDY.parent.mkdir(parents=True, exist_ok=True)
    STUDY.write_text(json.dumps(value, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(value, indent=2))


def approved_tokenizers():
    assets = json.loads((ROOT / "results/model_downloads.json").read_text(encoding="utf-8"))["models"]["qwen"]["files"]
    expected = {asset["file"].replace("\\", "/"): asset["sha256"] for asset in assets if "/tokenizer/" in asset["file"].replace("\\", "/")}
    if not expected or any(sha(ROOT / name) != digest for name, digest in expected.items()):
        raise ValueError("Official tokenizer differs from approved asset hashes")
    return expected


def verify():
    verify_baseline()
    value = json.loads(STUDY.read_text(encoding="utf-8"))
    for name, expected in {STUDY.relative_to(ROOT).as_posix(): sha(STUDY), **value["files"]}.items():
        blob = subprocess.check_output(["git", "show", "HEAD:"+name], cwd=ROOT)
        if sha(ROOT / name) != expected or hashlib.sha256(blob).hexdigest() != expected:
            raise ValueError("Commit registered development source unchanged: "+name)
    if value["registered_items"] != {i["id"]: item_hash(i) for i in selected_items()}:
        raise ValueError("Accepted development versions changed")
    if value["reused_m0_rows"] != {r["item_id"]+"/"+r["probe_id"]: item_hash(r) for r in baseline_rows(selected_items())}:
        raise ValueError("Registered baseline observations changed")
    return value


def seed_m0(item, journal):
    for source in baseline_rows([item]):
        probe = next(p for p in item["probes"] if p["id"] == source["probe_id"])
        row = {"id": source["probe_id"], "item_id": item["id"], "item_sha256": item_hash(item),
               "scenario_id": item["scenario_id"], "language": item["language"], "condition": "M0", "seed": 1,
               "probe_seed": 1, "gold": source["gold"], "predicted": source["predicted"],
               "correct": source["correct"], "error": source["error"], "source": probe["question"],
               "option_order": source["option_order"], "failure_type": probe["failure_type"], "cap_hit": False,
               "retained_memory_tokens": 0, "extraction_errors": [],
               "reused_from": {"source": (BASELINE_OUT / "dev_qwen_full_history.jsonl").relative_to(ROOT).as_posix(),
                               "row_sha256": item_hash(source), "study_sha256": source["study_sha256"]}}
        saved = journal.once(["probe", item["id"], "M0", 1, source["probe_id"]], lambda row=row: row)
        if saved != row:
            raise ValueError("Reused baseline was replaced or changed")


def read_records(stage):
    if not JOURNAL.exists():
        return []
    with closing(sqlite3.connect(JOURNAL.as_uri()+"?mode=ro", uri=True)) as db:
        return [json.loads(v) for k, v in db.execute("SELECT key,result FROM record ORDER BY key") if json.loads(k)[0] == stage]


def export_prefix(path, rows):
    text = "".join(encode(row)+"\n" for row in rows)
    prior = path.read_text(encoding="utf-8") if path.exists() else ""
    if not text.startswith(prior):
        raise ValueError("Refusing to replace completed exported development records")
    if text != prior or not path.exists():
        temporary = path.with_suffix(".tmp")
        temporary.write_text(text, encoding="utf-8", newline="\n")
        temporary.replace(path)


def export_call_log():
    if not CALLS.exists():
        return []
    with closing(sqlite3.connect(CALLS.as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        records = []
        for raw in db.execute("SELECT id,created_at,purpose,model,prompt_version,configuration,input_tokens,output_tokens,latency_ms,ok,error FROM model_calls WHERE user_id='evaluation' ORDER BY id"):
            row = dict(raw)
            row["configuration"] = {k: v for k, v in json.loads(row["configuration"]).items() if k != "tokenizer_path"}
            row["ok"] = bool(row["ok"])
            if row["error"] and row["error"] not in {"ReadTimeout", "ConnectTimeout", "ConnectError", "HTTPStatusError", "ReadError",
                    "JSONDecodeError", "Model hit its output limit; incomplete output was rejected",
                    "Request would exceed the configured context window; no truncation allowed",
                    "Runtime did not confirm the requested context window"}:
                row["error"] = "Other recorded error"
            records.append(row)
    export_prefix(OUT / "model_calls.jsonl", records)
    return records


def validate_rows(rows, items, study, baseline_sources):
    expected = {(i["id"], condition, seed, probe["id"]): (i, probe)
                for i in items for condition in study["conditions"]
                for seed in ([1] if condition == "M0" else study["summary_seeds"]) for probe in i["probes"]}
    seen = set()
    for row in rows:
        key = row["item_id"], row["condition"], row["seed"], row["id"]
        if key in seen or key not in expected:
            raise ValueError("Unknown or duplicate retained-development observation")
        item, probe = expected[key]
        if (row["item_sha256"] != item_hash(item) or row["scenario_id"] != item["scenario_id"]
                or row["language"] != item["language"] or row["gold"] != probe["answer"] or row["probe_seed"] != 1
                or row["correct"] is not (row["error"] is None and row["predicted"] == probe["answer"])):
            raise ValueError("Retained-development observation does not match its accepted source/key")
        if row["condition"] == "M0":
            proof = row.get("reused_from", {})
            baseline_key = item["id"]+"/"+probe["id"]
            source = baseline_sources.get(baseline_key)
            if (source is None or proof.get("row_sha256") != study["reused_m0_rows"].get(baseline_key)
                    or item_hash(source) != proof["row_sha256"]
                    or proof.get("study_sha256") != source["study_sha256"]
                    or any(row[k] != source[k] for k in ("gold", "predicted", "correct", "error", "option_order"))):
                raise ValueError("M0 reuse is missing its registered provenance")
        if row["condition"] != "M0" and row["error"] is None:
            tokens = row["retained_memory_tokens"]
            if type(tokens) is not int or not 0 <= tokens <= study["configuration"]["memory_budget"]:
                raise ValueError("Successful observation exceeded the complete retained-memory budget")
        seen.add(key)
    return len(expected)


def report():
    value = verify()
    items = selected_items()
    rows = read_records("probe")
    sources = {r["item_id"]+"/"+r["probe_id"]: r for r in baseline_rows(items)}
    expected = validate_rows(rows, items, value, sources)
    OUT.mkdir(parents=True, exist_ok=True)
    export_prefix(OUT / "observations.jsonl", rows)
    calls = export_call_log()
    groups = []
    for lang in LANGUAGES:
        for condition in value["conditions"]:
            selected = [r for r in rows if r["language"] == lang and r["condition"] == condition]
            seeds = [1] if condition == "M0" else value["summary_seeds"]
            per_seed = [{"seed": seed, "observations": sum(r["seed"] == seed for r in selected),
                         "accuracy": mean(r["correct"] for r in selected if r["seed"] == seed)
                             if any(r["seed"] == seed for r in selected) else None} for seed in seeds]
            complete_rates = [r["accuracy"] for r in per_seed if r["observations"] == sum(len(i["probes"]) for i in items if i["language"] == lang)]
            groups.append({"language": lang, "condition": condition, "observed": len(selected),
                           "correct": sum(r["correct"] for r in selected), "errors": sum(bool(r["error"]) for r in selected),
                           "per_seed": per_seed, "mean_seed_accuracy": mean(complete_rates) if len(complete_rates) == len(seeds) else None,
                           "seed_sd": stdev(complete_rates) if len(complete_rates) == len(seeds) and len(seeds) > 1 else None})
    summaries = read_records("summary")
    if len(rows) == expected:
        with closing(sqlite3.connect(JOURNAL.as_uri()+"?mode=ro", uri=True)) as db:
            preparation_rows = [{"key": json.loads(k), **json.loads(v)} for k, v in db.execute("SELECT key,result FROM record ORDER BY key")
                                if json.loads(k)[0] in {"summary", "ledger"}]
        export_prefix(OUT / "preparations.jsonl", preparation_rows)
    result = {"checked_at": datetime.now(timezone.utc).isoformat(), "study_sha256": sha(STUDY),
              "status": "complete_development_calibration" if len(rows) == expected else "incomplete_development_calibration",
              "observations": len(rows), "expected_observations": expected, "rows": groups,
              "summary_attempts": len(summaries), "summary_errors": sum(bool(r["error"]) for r in summaries),
              "summary_cap_hits": sum(r["value"]["cap_hit"] for r in summaries if r["error"] is None),
              "new_model_calls": len(calls), "reused_m0_observations": sum("reused_from" in r for r in rows),
              "held_out_results": False, "original_model_gate_waived": False, "original_study_complete": False,
              "baseline_gate_status_as_of_report": "not_assessed_by_this_development_only_module",
              "limitations": value["limitations"]}
    (OUT / "analysis.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2))
    return result


def run():
    value = verify()
    if model_digests()["qwen"] != value["model_digest"]:
        raise ValueError("Approved local model digest changed")
    for name, digest in value["tokenizer_files"].items():
        if sha(ROOT / name) != digest:
            raise ValueError("Approved local tokenizer changed")
    with closing(sqlite3.connect(ROOT / "runtime/memory-development-runner.lock.db", timeout=0)) as lock:
        lock.execute("BEGIN EXCLUSIVE")
        cfg = value["configuration"]
        settings = Settings(**cfg, tokenizer_path=str(ROOT / "models/qwen/tokenizer"),
                            database_url=f"sqlite:///{CALLS.as_posix()}")
        engine = make_engine(settings.database_url)
        Base.metadata.create_all(engine)
        client = CapturedClient(ModelClient(settings, factory(engine), Clock()), OUT / "responses.jsonl", sha(STUDY))
        with closing(sqlite3.connect(JOURNAL)) as db:
            journal = Journal(db, {"study_sha256": sha(STUDY), "development_only": True})
            for item in selected_items():
                seed_m0(item, journal)
                collect_item(item, client, settings, journal)
                report()
                print("Checkpointed accepted development item "+item["id"], flush=True)
    return report()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "run", "report"))
    args = parser.parse_args()
    if args.operation == "prepare":
        prepare()
    elif args.operation == "run":
        run()
    else:
        report()


if __name__ == "__main__":
    main()
