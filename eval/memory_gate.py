"""Verify the development checkpoints before selecting a memory-pilot model."""
import argparse
import hashlib
import json
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from eval.common import ROOT, read_jsonl
from eval.metrics import latency
from eval.run_reviewed import verify_freeze

DIRECTORY = ROOT / "results/a4_closeout"
MODELS = ("qwen", "alif")
LANGUAGES = ("en", "ur", "ru")


def item_hash(item):
    return hashlib.sha256(json.dumps(item, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def accepted_items():
    verify_freeze()
    authorization = json.loads((ROOT / "docs/authorizations.json").read_text(encoding="utf-8"))
    data = ROOT / "data/available_eval"
    if authorization.get("include_abdullah_actual_reviews", {}).get("approved"):
        from eval.expanded_evidence import DATA, verify_expanded
        verify_expanded()
        data = DATA
    original = read_jsonl(data / "dev/memory.jsonl")
    directory = ROOT / "data/final_closeout"
    additions = directory / "accepted_dev.jsonl"
    if additions.exists():
        evidence = json.loads((directory / "accepted_dev_evidence.json").read_text(encoding="utf-8"))["items"]
        for item in read_jsonl(additions):
            record = evidence.get(item["id"], {})
            if (record.get("item_sha256") != item_hash(item) or record.get("accepted") is not True
                    or record.get("member_id") not in {"23i-0684", "23i-0526", "23i-0756"}
                    or not record.get("cloud_event_id")
                    or record.get("verdict", {}).get("cloud_event_id") != record["cloud_event_id"]
                    or record["verdict"].get("data", {}).get("decision") != "accept"):
                raise ValueError(f"{item['id']}: missing matching human acceptance")
            original.append(item)
    identities = {(i["scenario_id"], i["language"]) for i in original}
    if len({i["id"] for i in original}) != len(original) or len(identities) != len(original):
        raise ValueError("Duplicate development scenario or item")
    for item in original:
        if (item["component"] != "memory" or item["split"] != "dev" or item["language"] not in LANGUAGES
                or len({p["id"] for p in item["probes"]}) != 9 or len(item["probes"]) != 9):
            raise ValueError(f"{item['id']}: expected nine unique probes on a development memory item")
    return original


def observations(items, model, path):
    expected = {}
    for item in items:
        digest = item_hash(item)
        for probe in item["probes"]:
            expected[item["id"], probe["id"]] = (digest, item, probe)
    seen = set()
    rows = read_jsonl(path) if path.exists() else []
    for row in rows:
        key = row["item_id"], row["probe_id"]
        if key in seen or key not in expected:
            raise ValueError(f"Unexpected or duplicate {model} development observation: {key}")
        digest, item, probe = expected[key]
        correct = row["error"] is None and row["predicted"] == probe["answer"]
        if (row["item_sha256"] != digest or row["model"] != f"anchor-{model}"
                or row["stage"] != "development_full_history" or row["scenario_id"] != item["scenario_id"]
                or row["language"] != item["language"] or row["gold"] != probe["answer"]
                or row["correct"] is not correct):
            raise ValueError(f"Development observation failed integrity check: {key}")
        seen.add(key)
    return rows


def selection(items, directory):
    scenario_sets = [{i["scenario_id"] for i in items if i["language"] == lang} for lang in LANGUAGES]
    matched = all(len(ids) == 5 and ids == scenario_sets[0] for ids in scenario_sets)
    result = {}
    for model in MODELS:
        rows = observations(items, model, directory / f"dev_{model}_full_history.jsonl")
        languages = {}
        for lang in LANGUAGES:
            group = [r for r in rows if r["language"] == lang]
            languages[lang] = {
                "accepted_scenarios": sum(i["language"] == lang for i in items),
                "expected_accepted_probes": sum(len(i["probes"]) for i in items if i["language"] == lang),
                "observed_probes": len(group),
                "correct": sum(r["correct"] for r in group),
                "errors": sum(bool(r["error"]) for r in group),
                "observed_accuracy": sum(r["correct"] for r in group) / len(group) if group else None,
            }
        full = matched and all(g["observed_probes"] == g["expected_accepted_probes"] for g in languages.values())
        accuracies = [g["observed_accuracy"] for g in languages.values()]
        result[model] = {
            "languages": languages, "complete_matched_development": full,
            "eligible": all(a >= 0.85 for a in accuracies) if full else None,
            "macro_accuracy": sum(accuracies) / len(accuracies) if full else None,
            "observed_errors": dict(Counter(r["error"] for r in rows if r["error"])),
        }
    status, selected = "incomplete_development", None
    if all(candidate["complete_matched_development"] for candidate in result.values()):
        eligible = [model for model in MODELS if result[model]["eligible"]]
        status = "no_eligible_candidate"
        if eligible:
            best = max(result[m]["macro_accuracy"] for m in eligible)
            winners = [m for m in eligible if result[m]["macro_accuracy"] == best]
            status = "tie_requires_student_decision" if len(winners) > 1 else "selected"
            selected = winners[0] if len(winners) == 1 else None
    return {"status": status, "selected_model": selected, "models": result,
            "five_matched_scenarios_per_language": matched, "minimum_accuracy_per_language": 0.85,
            "held_out_results": False}


def export_calls(target, database=None):
    """Export the dedicated development database's timing records without private paths or input text."""
    database = database or ROOT / "runtime/a4-closeout.db"
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        records = db.execute("""
            SELECT id, created_at, model, prompt_version, configuration, input_tokens, output_tokens,
                   latency_ms, ok, error FROM model_calls
            WHERE purpose = 'probe' AND user_id = 'evaluation' AND model IN ('anchor-qwen','anchor-alif')
            ORDER BY id
        """)
        rows = []
        for raw in records:
            row = dict(raw)
            config = json.loads(row.pop("configuration"))
            row["configuration"] = {k: config[k] for k in (
                "runtime", "quantization", "temperature", "seed", "max_tokens", "context_window",
                "runtime_context_window", "prompt_format", "tool_mode", "thinking") if k in config}
            if row["error"] and row["error"] not in {
                "ReadTimeout", "ConnectTimeout", "ConnectError", "HTTPStatusError", "ReadError",
                "KeyError", "JSONDecodeError", "Model hit its output limit; incomplete output was rejected",
                "Request would exceed the configured context window; no truncation allowed",
                "Runtime did not confirm the requested context window"}:
                row["error"] = "Other recorded error"
            row["ok"] = bool(row["ok"])
            rows.append(row)
    existing = json.loads(target.read_text(encoding="utf-8")) if target.exists() else []
    if rows[:len(existing)] != existing:
        raise ValueError("Previous exported call records differ; refusing to replace them")
    if rows != existing or not target.exists():
        temporary = target.with_suffix(".tmp")
        temporary.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8", newline="\n")
        temporary.replace(target)


def call_summary(path):
    rows = json.loads(path.read_text(encoding="utf-8"))
    return {model: dict(
        latency([r["latency_ms"] for r in rows if r["model"] == f"anchor-{model}"]),
        error_counts=dict(Counter(r["error"] for r in rows if r["model"] == f"anchor-{model}" and not r["ok"])),
        input_tokens=sum(r["input_tokens"] for r in rows if r["model"] == f"anchor-{model}"),
        output_tokens=sum(r["output_tokens"] for r in rows if r["model"] == f"anchor-{model}"),
    ) for model in MODELS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--export-calls", action="store_true", help="Update the shared timing file from the private laptop database")
    parser.add_argument("--paper-table", action="store_true", help="Write the development table after both models finish all currently accepted probes")
    args = parser.parse_args()
    report = selection(accepted_items(), DIRECTORY)
    if args.paper_table:
        candidates = report["models"]
        if any(g["observed_probes"] != g["expected_accepted_probes"]
               for candidate in candidates.values() for g in candidate["languages"].values()):
            raise SystemExit("Finish both models' accepted development probes before building the table")
        lines = [
            r"\begin{table}[t]\centering\small",
            r"\caption{Follow-up full-history development checks. Failures count as wrong. This is development evidence.}",
            r"\begin{tabular}{llrrrr}\hline",
            r"Model & Language & Stories & Probes & Correct (\%) & Errors\\\hline",
        ]
        for model, candidate in candidates.items():
            for language, row in candidate["languages"].items():
                name = {"en": "English", "ur": "Urdu", "ru": "Roman Urdu"}[language]
                accuracy = "--" if row["observed_accuracy"] is None else f"{100*row['observed_accuracy']:.1f}"
                lines.append(f"{model.title()} & {name} & {row['accepted_scenarios']} & {row['observed_probes']} & {accuracy} & {row['errors']}" + r"\\")
        lines += [r"\hline\end{tabular}\end{table}", ""]
        (ROOT / "submission/a4/paper/generated/development.tex").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    shared = DIRECTORY / "development_calls.json"
    if args.export_calls:
        export_calls(shared)
    if shared.exists():
        report["exported_call_timings"] = call_summary(shared)
        report["timing_scope"] = "Saved development calls, including failures. Token counts on a timeout are client estimates."
    report["checked_at"] = datetime.now(timezone.utc).isoformat()
    rendered = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.out:
        args.out.write_text(rendered, encoding="utf-8", newline="\n")
    print(rendered)


if __name__ == "__main__":
    main()
