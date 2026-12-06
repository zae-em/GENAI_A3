"""Resumable full-history development checks on genuinely accepted memory items only."""
import argparse
import hashlib
import json
import os
from datetime import datetime, timezone

from app.core.clock import Clock
from app.core.config import ROOT, Settings
from app.llm.client import ModelClient
from app.models.db import Base, factory, make_engine
from eval.run_pilot import answer
from eval.run_reviewed import verify_freeze


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["qwen", "alif"], required=True)
    args = parser.parse_args()
    verify_freeze()
    original = [json.loads(x) for x in (ROOT / "data/available_eval/dev/memory.jsonl").read_text(encoding="utf-8").splitlines() if x]
    additional_path = ROOT / "data/final_closeout/accepted_dev.jsonl"
    additional = [json.loads(x) for x in additional_path.read_text(encoding="utf-8").splitlines() if x] if additional_path.exists() else []
    evidence_path = ROOT / "data/final_closeout/accepted_dev_evidence.json"
    evidence = json.loads(evidence_path.read_text(encoding="utf-8")) if evidence_path.exists() else {"items": {}}
    for item in additional:
        digest = hashlib.sha256(json.dumps(item, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        accepted = evidence["items"].get(item["id"], {})
        if digest != accepted.get("item_sha256") or accepted.get("accepted") is not True or not accepted.get("cloud_event_id"):
            raise ValueError("Additional development data lacks hash-matching actual human acceptance")
    items = {item["id"]: item for item in original + additional}
    if any(row["split"] != "dev" for row in items.values()):
        raise ValueError("Development runner refuses held-out test examples")
    settings = Settings(database_url=f"sqlite:///{(ROOT / 'runtime/a4-closeout.db').as_posix()}",
        model="anchor-qwen" if args.model == "qwen" else "anchor-alif",
        tokenizer_path=str(ROOT / "models" / args.model / "tokenizer"),
        tool_mode="native" if args.model == "qwen" else "json",
        prompt_format="official_chat" if args.model == "qwen" else "plain_roles")
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    client = ModelClient(settings, factory(engine), Clock())
    directory = ROOT / "results/a4_closeout"
    directory.mkdir(parents=True, exist_ok=True)
    checkpoint = directory / f"dev_{args.model}_full_history.jsonl"
    rows = [json.loads(line) for line in checkpoint.read_text(encoding="utf-8").splitlines() if line] if checkpoint.exists() else []
    completed = {(r["item_id"], r["probe_id"], r["item_sha256"]) for r in rows}
    for item in sorted(items.values(), key=lambda x: x["id"]):
        digest = hashlib.sha256(json.dumps(item, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        for probe in item["probes"]:
            if (item["id"], probe["id"], digest) in completed:
                continue
            predicted, order, error = None, None, None
            try:
                predicted, order = answer(client, item["history"], "", probe, item["language"], 1)
            except Exception as exc:
                error = type(exc).__name__
            row = {"item_id": item["id"], "scenario_id": item["scenario_id"], "language": item["language"],
                   "probe_id": probe["id"], "item_sha256": digest, "gold": probe["answer"],
                   "predicted": predicted, "option_order": order, "correct": predicted == probe["answer"] and error is None,
                   "error": error, "model": settings.model, "stage": "development_full_history",
                   "completed_at": datetime.now(timezone.utc).isoformat()}
            with checkpoint.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            rows.append(row)
            print(json.dumps({"model": args.model, "completed": len(rows), "item": item["id"],
                              "probe": probe["id"], "error": error}), flush=True)
    languages = {}
    for language in ("en", "ur", "ru"):
        selected = [row for row in rows if row["language"] == language]
        languages[language] = {"probes": len(selected), "scenario_versions": len({r["item_id"] for r in selected}),
                              "accuracy": sum(r["correct"] for r in selected) / len(selected) if selected else None}
    gate_complete = all(value["scenario_versions"] >= 5 for value in languages.values())
    result = {"stage": "development_only", "model": settings.model, "languages": languages,
              "five_scenarios_in_each_language": gate_complete,
              "eligible_at_original_gate": gate_complete and all(v["accuracy"] >= .85 for v in languages.values()),
              "missing_data_is_not_a_model_failure": True,
              "full_study_or_test_results": False}
    (directory / f"dev_{args.model}_full_history_summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
