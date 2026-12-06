"""Resumable full-history development checks on genuinely accepted memory items only."""
import argparse
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from app.core.clock import Clock
from app.core.config import ROOT, Settings
from app.llm.client import ModelClient
from app.models.db import Base, factory, make_engine
from eval.memory_gate import accepted_items, item_hash, observations, selection
from eval.run_pilot import answer


def run(model, *, answer_function=answer, output_directory=None, settings_overrides=None, study_sha256=None):
    items = accepted_items()
    configuration = dict(database_url=f"sqlite:///{(ROOT / 'runtime/a4-closeout.db').as_posix()}",
        model=f"anchor-{model}", tokenizer_path=str(ROOT / "models" / model / "tokenizer"),
        tool_mode="native" if model == "qwen" else "json", prompt_format="official_chat" if model == "qwen" else "plain_roles")
    configuration.update(settings_overrides or {})
    settings = Settings(**configuration)
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    client = ModelClient(settings, factory(engine), Clock())
    directory = output_directory or ROOT / "results/a4_closeout"
    directory.mkdir(parents=True, exist_ok=True)
    checkpoint = directory / f"dev_{model}_full_history.jsonl"
    rows = observations(items, model, checkpoint)
    if study_sha256 and any(row.get("study_sha256") != study_sha256 or row.get("context_version") != "timed_v2" for row in rows):
        raise ValueError("Cannot mix timed development configurations")
    completed = {(r["item_id"], r["probe_id"], r["item_sha256"]) for r in rows}
    for item in sorted(items, key=lambda x: x["id"]):
        digest = item_hash(item)
        for probe in item["probes"]:
            if (item["id"], probe["id"], digest) in completed:
                continue
            predicted, order, error = None, None, None
            try:
                predicted, order = answer_function(client, item["history"], "", probe, item["language"], 1)
            except Exception as exc:
                error = type(exc).__name__
            row = {"item_id": item["id"], "scenario_id": item["scenario_id"], "language": item["language"],
                   "probe_id": probe["id"], "item_sha256": digest, "gold": probe["answer"],
                   "predicted": predicted, "option_order": order, "correct": predicted == probe["answer"] and error is None,
                   "error": error, "model": settings.model, "stage": "development_full_history",
                   "completed_at": datetime.now(timezone.utc).isoformat()}
            if study_sha256:
                row.update(study_sha256=study_sha256, context_version="timed_v2")
            with checkpoint.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            rows.append(row)
            print(json.dumps({"model": model, "completed": len(rows), "item": item["id"],
                              "probe": probe["id"], "error": error}), flush=True)
    languages = {}
    for language in ("en", "ur", "ru"):
        selected = [row for row in rows if row["language"] == language]
        languages[language] = {"probes": len(selected), "scenario_versions": len({r["item_id"] for r in selected}),
                              "accuracy": sum(r["correct"] for r in selected) / len(selected) if selected else None}
    gate = selection(items, directory)
    result = {"stage": "development_only", "model": settings.model, "languages": languages,
              "five_scenarios_in_each_language": gate["five_matched_scenarios_per_language"],
              "eligible_at_original_gate": gate["models"][model]["eligible"],
              "missing_data_is_not_a_model_failure": True,
              "full_study_or_test_results": False}
    (directory / f"dev_{model}_full_history_summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["qwen", "alif"], required=True)
    args = parser.parse_args()
    if (ROOT / "results/a4_closeout/legacy_time_context_stop.json").exists():
        raise SystemExit("Legacy capture omitted source clocks. Use python -m eval.timed_development run --model "+args.model)
    directory = ROOT / "runtime"
    directory.mkdir(exist_ok=True)
    with closing(sqlite3.connect(directory / "memory-development-runner.lock.db", timeout=0)) as lock:
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            raise SystemExit("Another development model runner is active") from exc
        run(args.model)


if __name__ == "__main__":
    main()
