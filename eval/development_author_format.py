"""Register/resume an author-format development comparison; never run held-out data."""
import argparse
import hashlib
import json
import sqlite3
import subprocess
from contextlib import closing
from datetime import datetime, timezone

from app.core.config import ROOT
from eval.author_format_probe import SOURCE, AlifAuthorTokenizer, answer, author_template
from eval.common import read_jsonl, sha
from eval.memory_gate import accepted_items, call_summary, export_calls, item_hash, observations, selection
from eval.run_memory_development import run
from eval.run_memory_pilot import export_once
from eval.timed_development_cached import FILES as ORIGINAL_FILES
from eval.timed_development_cached import OUT as ORIGINAL_OUT
from eval.timed_development_cached import STUDY as ORIGINAL_STUDY
from eval.timed_development_cached import model_digests
from eval.timed_probe_cached import messages

STUDY = ROOT / "data/memory_development_v4/study.json"
OUT = ROOT / "results/a4_memory_v4"
DATABASE = ROOT / "runtime/a4-memory-v4.db"
REUSED = ORIGINAL_OUT / "dev_qwen_full_history.jsonl"
FILES = ORIGINAL_FILES + ["eval/development_author_format.py", "eval/author_format_probe.py",
                          "results/a4_closeout/alif_format_source.json", "data/memory_development_v3/study.json"]


def canonical_sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def prepare():
    if STUDY.exists() or any(OUT.glob("dev_*_full_history.jsonl")):
        raise ValueError("Author-format study already registered; preserve it")
    original = json.loads(ORIGINAL_STUDY.read_text(encoding="utf-8"))
    items = accepted_items()
    reused = observations(items, "qwen", REUSED)
    if any(row.get("study_sha256") != sha(ORIGINAL_STUDY) for row in reused):
        raise ValueError("Qwen source observations belong to another study")
    tokenizer = AlifAuthorTokenizer(str(ROOT / "models/alif/tokenizer"), "plain_roles")
    maximum = max(tokenizer.chat_count(messages(item["history"], "", probe, 1)[0])
                  for item in items for probe in item["probes"])
    if maximum+original["max_output_tokens"]+original["client_reserve"] > original["context_window"]:
        raise ValueError("Author envelope does not fit the original capacity; register a different design")
    _, template_digest = author_template()
    value = {"registered_at": datetime.now(timezone.utc).isoformat(), "version": "timed_development_author_format_v4",
        "purpose": "Development model check using the author-linked Alif input envelope",
        "context_schema": "timed_v2", "prior_study": ORIGINAL_STUDY.relative_to(ROOT).as_posix(),
        "prior_study_sha256": sha(ORIGINAL_STUDY), "context_window": original["context_window"],
        "model_timeout_seconds": original["model_timeout_seconds"], "temperature": 0, "seed": 1,
        "max_output_tokens": original["max_output_tokens"], "model_digests": model_digests(),
        "files": {name: sha(ROOT / name) for name in FILES},
        "registered_items": {item["id"]: item_hash(item) for item in items},
        "qwen_reuse": {"source": REUSED.relative_to(ROOT).as_posix(), "canonical_lf_sha256": canonical_sha(REUSED),
                      "rows": len(reused), "row_sha256": {row["item_id"]+"/"+row["probe_id"]: item_hash(row) for row in reused},
                      "reason": "Identical unchanged Qwen request construction, decoding, model digest and source clocks; failures retained"},
        "alif_serialization": {"logical_input": "plain role-labelled conversation", "transport": "raw completion",
             "envelope": "Author-linked Alpaca Instruction/Response template", "template_sha256": template_digest,
             "bos": "Explicit begin_of_text matches approved tokenizer post-processing in the author's notebook",
             "trace": "Each Alif prompt_version includes the envelope hash; prompt_format names the raw role interface",
             "maximum_input_tokens": maximum, "source": SOURCE.relative_to(ROOT).as_posix()},
        "changed_from_v3": ["Alif outer input envelope", "Alif explicit BOS token"],
        "old_alif_outputs_preserved_not_reused": True, "test_data": False,
        "interpretation": "Prospective development correction, not a held-out or isolated causal prompt-effect study"}
    STUDY.parent.mkdir(parents=True, exist_ok=True)
    STUDY.write_text(json.dumps(value, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(value, indent=2))


def verify():
    value = json.loads(STUDY.read_text(encoding="utf-8"))
    for name, digest in {STUDY.relative_to(ROOT).as_posix(): sha(STUDY), **value["files"]}.items():
        blob = subprocess.check_output(["git", "show", "HEAD:"+name], cwd=ROOT)
        if sha(ROOT / name) != digest or hashlib.sha256(blob).hexdigest() != digest:
            raise ValueError("Commit registered author-format source unchanged: "+name)
    source_blob = subprocess.check_output(["git", "show", "HEAD:"+value["qwen_reuse"]["source"]], cwd=ROOT)
    if (canonical_sha(REUSED) != value["qwen_reuse"]["canonical_lf_sha256"]
            or hashlib.sha256(source_blob).hexdigest() != value["qwen_reuse"]["canonical_lf_sha256"]):
        raise ValueError("Registered Qwen reuse source changed")
    for item in accepted_items():
        if value["registered_items"].get(item["id"]) != item_hash(item):
            raise ValueError("Development item changed after author-format registration")
    return value


def seed_reuse(value):
    target = OUT / "dev_qwen_full_history.jsonl"
    OUT.mkdir(parents=True, exist_ok=True)
    expected = []
    for source in observations(accepted_items(), "qwen", REUSED):
        key = source["item_id"]+"/"+source["probe_id"]
        if value["qwen_reuse"]["row_sha256"].get(key) != item_hash(source):
            raise ValueError("Qwen reused row differs from registration")
        expected.append(dict(source, study_sha256=sha(STUDY), reused_from={"source": value["qwen_reuse"]["source"],
                       "row_sha256": item_hash(source), "study_sha256": source["study_sha256"]}))
    if target.exists():
        existing = read_jsonl(target)
        if existing[:len(expected)] != expected:
            raise ValueError("Reused observations are missing or changed; do not recapture their failures")
        return
    export_once(target, "".join(json.dumps(row, ensure_ascii=False)+"\n" for row in expected))


def report():
    value = verify()
    items = accepted_items()
    for model in ("qwen", "alif"):
        for row in observations(items, model, OUT / f"dev_{model}_full_history.jsonl"):
            if row.get("study_sha256") != sha(STUDY):
                raise ValueError("Author-format rows belong to another study")
            if row.get("reused_from"):
                original = {k: v for k, v in row.items() if k != "reused_from"}
                original["study_sha256"] = row["reused_from"]["study_sha256"]
                key = row["item_id"]+"/"+row["probe_id"]
                if (model != "qwen" or item_hash(original) != value["qwen_reuse"]["row_sha256"].get(key)
                        or item_hash(original) != row["reused_from"]["row_sha256"]):
                    raise ValueError("Qwen reuse provenance differs")
    result = selection(items, OUT)
    if DATABASE.exists():
        export_calls(OUT / "new_model_calls.json", DATABASE)
    reused_calls = json.loads((ORIGINAL_OUT / "model_calls.json").read_text(encoding="utf-8"))
    reused_calls = [dict(row, capture_namespace="reused_v3_qwen") for row in reused_calls if row["model"] == "anchor-qwen"]
    new_path = OUT / "new_model_calls.json"
    captured = json.loads(new_path.read_text(encoding="utf-8")) if new_path.exists() else []
    combined = reused_calls+[dict(row, capture_namespace="captured_v4") for row in captured]
    if len(reused_calls) != value["qwen_reuse"]["rows"]:
        raise ValueError("Reused Qwen timing coverage differs from registered observations")
    (OUT / "model_calls.json").write_text(json.dumps(combined, indent=2)+"\n", encoding="utf-8")
    result.update(version=value["version"], study_sha256=sha(STUDY),
                  checked_at=datetime.now(timezone.utc).isoformat(), call_timings=call_summary(OUT / "model_calls.json"),
                  held_out_results=False, qwen_reused_observations=value["qwen_reuse"]["rows"],
                  prior_alif_format_scores_not_used_for_selection=True)
    (OUT / "development_progress.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "run", "report"))
    parser.add_argument("--model", choices=("qwen", "alif"))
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
        raise ValueError("Approved model digests changed")
    with closing(sqlite3.connect(ROOT / "runtime/memory-development-runner.lock.db", timeout=0)) as lock:
        lock.execute("BEGIN EXCLUSIVE")
        seed_reuse(value)
        report()
        run(args.model, answer_function=answer, output_directory=OUT,
            settings_overrides={"context_window": value["context_window"],
                                "model_timeout_seconds": value["model_timeout_seconds"],
                                "database_url": f"sqlite:///{DATABASE.as_posix()}"}, study_sha256=sha(STUDY))
    report()


if __name__ == "__main__":
    main()
