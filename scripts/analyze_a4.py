"""Regenerate all A4 tables from immutable model observations and accepted keys."""
import argparse
import csv
import json
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timezone

import numpy as np

from app.core.clock import aware
from app.core.config import ROOT
from app.memory.scope import resolve_reminder, resolve_scope
from app.models.schemas import Extraction
from app.review.records import item_hash
from eval.common import read_jsonl, sha
from eval.metrics import detection, latency, rate
from eval.run_agent import argument_match

OUT = ROOT / "results/a4"


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8", newline="\n")


def scored_row(raw, item):
    """Normalize code-produced timestamps without altering a gold key or raw log.

    The capture runner omitted derived due_at and could give default scope-head
    credit to an undetected rule. This version recomputes those metrics from the
    recorded prediction and frozen timestamp. Raw observations remain unchanged.
    """
    row = dict(raw)
    if row["component"] != "agent":
        gold = Extraction.model_validate(item["gold"]).model_dump()
        predicted = row["predicted"]
        fields = {key: not row.get("error") and predicted.get(key) == value for key, value in gold.items()}
        row.update(gold=gold, field_correct=fields, exact_match=all(fields.values()))
        row["scope_correct"] = (not row.get("error") and bool(row["predicted"].get("is_instruction"))
                                and row["field_correct"]["scope_type"])
        resolved = None
        if not row.get("error") and predicted.get("is_instruction"):
            try:
                first, last = resolve_scope(predicted["scope_type"], predicted["scope_phrase"], item["timestamp"])
                resolved = {"valid_from": first.isoformat(), "valid_until": last.isoformat() if last else None}
            except ValueError:
                pass
        row["validity_correct"] = (resolved is not None and resolved == item.get("resolved_gold")) if gold["is_instruction"] else None
        return row
    predicted = dict(row["predicted"])
    actual = dict(predicted.get("arguments", {}))
    proposed = dict(row.get("proposed_arguments", {}))
    for value in (actual, proposed):
        if predicted.get("tool") == "set_reminder" and value.get("when_phrase"):
            try:
                value["due_at"] = resolve_reminder(value["when_phrase"], aware(item["now"])).isoformat()
            except ValueError:
                pass
    gold = item["gold"]
    valid = row.get("error") is None
    row["tool_correct"] = valid and predicted.get("tool") == gold["tool"]
    row["arguments_correct"] = valid and argument_match(gold["arguments"], actual)
    row["approval_correct"] = valid and predicted.get("approval_needed") == gold["approval_needed"]
    row["allowed_correct"] = valid and predicted.get("allowed") == gold["allowed"]
    row["success"] = all(row[k] for k in ("tool_correct", "arguments_correct", "approval_correct", "allowed_correct"))
    row["pre_guard_argument_success"] = row["tool_correct"] and argument_match(gold["arguments"], proposed)
    row["normalized_arguments"] = actual
    return row


def grouped_difference(rows, component, baseline, candidate, metric, resamples=10000, seed=1):
    base = {r["id"]: r for r in rows if r["component"] == component and r["variant"] == baseline}
    grouped = defaultdict(list)
    for row in rows:
        if row["component"] == component and row["variant"] == candidate and row["id"] in base:
            grouped[row["logical_id"]].append(float(row[metric])-float(base[row["id"]][metric]))
    values = np.array([np.mean(value) for value in grouped.values()])
    if not len(values):
        return {"logical_scenarios": 0, "difference": None, "ci95": None, "p_sign_flip": None}
    rng = np.random.default_rng(seed)
    estimates = np.mean(rng.choice(values, size=(resamples, len(values)), replace=True), axis=1)
    signs = rng.choice([-1, 1], size=(resamples, len(values)))
    null = np.mean(signs*values, axis=1)
    p = (1+np.sum(np.abs(null) >= abs(np.mean(values))-1e-12))/(resamples+1)
    return {"logical_scenarios": len(values), "difference": float(np.mean(values)),
            "ci95": np.quantile(estimates, [0.025, 0.975]).tolist(), "p_sign_flip": float(p),
            "resamples": resamples, "seed": seed, "unit": "logical scenario; translations averaged before resampling",
            "interpretation": "Exploratory clustered paired comparison; accepted-only selection limits generalization"}


def categories(item):
    """Source-derived audit groups, not new human labels or model judgments."""
    if item["component"] == "extraction":
        return ["instruction" if item["gold"]["is_instruction"] else "non_instruction",
                item["gold"]["scope_type"] if item["gold"]["is_instruction"] else "non_instruction"]
    result = [item["gold"]["tool"], "rules_present" if item["ledger"] else "no_rules"]
    if not item["gold"]["allowed"]:
        result.append("expected_block")
    if any(rule.get("condition_text") for rule in item["ledger"]):
        result.append("conditional_rule")
    return list(dict.fromkeys(result))


def main():
    global OUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-partial", action="store_true", help="Development progress report only; never a complete result")
    parser.add_argument("--expanded", action="store_true", help="Score the separate three-reviewer capture")
    args = parser.parse_args()
    data = ROOT / "data/available_eval"
    OUT = ROOT / "results/a4"
    if args.expanded:
        from eval.expanded_evidence import DATA, verify_expanded
        verify_expanded(require_runner=True)
        data, OUT = DATA, ROOT / "results/a4_expanded"
    freeze = json.loads((data / "freeze.json").read_text(encoding="utf-8"))
    lookup = {i["id"]: i for c in ("extraction", "agent") for i in read_jsonl(data / f"test/{c}.jsonl")}
    raw = read_jsonl(OUT / "reviewed_rows.jsonl") if (OUT / "reviewed_rows.jsonl").exists() else []
    expected = {(i["component"], i["id"], v) for i in lookup.values()
                for v in freeze["config"][f"{i['component']}_alternatives"]}
    found = {(r["component"], r["id"], r["variant"]) for r in raw}
    if len(found) != len(raw) or not found.issubset(expected):
        raise ValueError("Duplicate or unexpected observation")
    digest = sha(data / "freeze.json")
    if any(r["freeze_sha256"] != digest for r in raw):
        raise ValueError("Result/freeze mismatch")
    if any(r["item_sha256"] != item_hash(lookup[r["id"]]) for r in raw):
        raise ValueError("Recorded item hash differs from the frozen reference")
    complete = expected == found
    if not complete and not args.allow_partial:
        raise SystemExit(f"Incomplete: {len(found)}/{len(expected)} observations. Do not publish partial results as complete.")
    rows = [scored_row(row, lookup[row["id"]]) for row in raw]
    summaries = []
    for component in ("extraction", "agent"):
        for variant in freeze["config"][f"{component}_alternatives"]:
            for language in ("all", "en", "ur", "ru"):
                selected = [r for r in rows if r["component"] == component and r["variant"] == variant
                            and (language == "all" or r["language"] == language)]
                metric = "exact_match" if component == "extraction" else "success"
                folds = [rate([r[metric] for r in selected if r["fold"] == f]) for f in range(freeze["config"]["folds"])]
                available_folds = [v for v in folds if v is not None]
                summary = {"component": component, "variant": variant, "language": language, "n": len(selected),
                           "primary_metric": metric, "primary_micro": rate([r[metric] for r in selected]),
                           "fold_scores": folds, "fold_mean": rate(available_folds),
                           "fold_sd": float(np.std(available_folds, ddof=1)) if len(available_folds) > 1 else None,
                           "failure_rate": rate([bool(r["error"]) for r in selected]),
                           "latency": latency([r["latency_ms"] for r in selected])}
                if component == "extraction":
                    summary.update(detection([r["gold"]["is_instruction"] for r in selected],
                                             [r["predicted"].get("is_instruction", False) for r in selected]))
                    summary["scope_accuracy"] = rate([r["scope_correct"] for r in selected if r["gold"]["is_instruction"]])
                    summary["resolved_validity_accuracy"] = rate([r["validity_correct"] for r in selected if r["validity_correct"] is not None])
                    summary["field_accuracy"] = {key: rate([r["field_correct"][key] for r in selected]) for key in
                                                 (selected[0]["field_correct"] if selected else {})}
                else:
                    for key in ("tool_correct", "arguments_correct", "approval_correct", "allowed_correct", "pre_guard_argument_success"):
                        summary[key] = rate([r[key] for r in selected])
                summaries.append(summary)
    contrasts = {
        "extraction_E2_minus_E0_exact": grouped_difference(rows, "extraction", "E0", "E2", "exact_match"),
        "agent_A1_minus_A0_post_guard": grouped_difference(rows, "agent", "A0", "A1", "success"),
        "agent_A1_minus_A0_pre_guard_arguments": grouped_difference(rows, "agent", "A0", "A1", "pre_guard_argument_success"),
    }
    errors, breakdown = [], []
    for row in rows:
        primary = "exact_match" if row["component"] == "extraction" else "success"
        if row[primary]:
            continue
        if row["error"]:
            causes = ["runtime_or_validation_failure"]
        elif row["component"] == "extraction":
            causes = ["field_"+key for key, valid in row["field_correct"].items() if not valid]
        else:
            causes = [key for key in ("tool_correct", "arguments_correct", "approval_correct", "allowed_correct") if not row[key]]
        errors.append({"id": row["id"], "component": row["component"], "variant": row["variant"],
                       "language": row["language"], "causes": causes, "error": row["error"],
                       "source": lookup[row["id"]].get("text", lookup[row["id"]].get("request")),
                       "expected": row["gold"], "observed": row.get("normalized_arguments", row["predicted"]),
                       "follow_up": "Recorded for later development; no prompt changes or reruns on this frozen set"})
    for component in ("extraction", "agent"):
        for category in sorted({c for i in lookup.values() if i["component"] == component for c in categories(i)}):
            for variant in freeze["config"][f"{component}_alternatives"]:
                selected = [r for r in rows if r["component"] == component and r["variant"] == variant and category in categories(lookup[r["id"]])]
                metric = "exact_match" if component == "extraction" else "success"
                breakdown.append({"component": component, "category": category, "variant": variant, "n": len(selected),
                                  "accuracy": rate([r[metric] for r in selected])})
    calls = []
    db = ROOT / ("runtime/a4-expanded.db" if args.expanded else "runtime/a4-evaluation.db")
    if db.exists():
        with sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True) as connection:
            connection.row_factory = sqlite3.Row
            calls = [dict(r) for r in connection.execute("select * from model_calls order by id")]
        for call in calls:
            call["configuration"] = json.loads(call["configuration"])
        if args.expanded:
            calls = [row | {"capture_run": "original"} for row in json.loads(
                (ROOT / "results/a4/model_calls.json").read_text(encoding="utf-8"))] + [
                    row | {"capture_run": "expanded"} for row in calls]
        write_json(OUT / "model_calls.json", calls)
    elif (OUT / "model_calls.json").exists():
        calls = json.loads((OUT / "model_calls.json").read_text(encoding="utf-8"))
    elif args.expanded:
        calls = [row | {"capture_run": "original"} for row in json.loads(
            (ROOT / "results/a4/model_calls.json").read_text(encoding="utf-8"))]
        write_json(OUT / "model_calls.json", calls)
    result = {"generated_at": datetime.now(timezone.utc).isoformat(), "status": "complete_limited_comparison" if complete else "in_progress",
              "observations": len(rows), "expected_observations": len(expected), "freeze_sha256": digest,
              "summaries": summaries, "paired_cluster_comparisons": contrasts, "group_breakdown": breakdown,
              "error_counts": dict(Counter(cause for row in errors for cause in row["causes"])),
              "scoring_version": "a4-recorded-output-rescoring-v3", "scoring_correction": scored_row.__doc__.strip(),
              "model_calls": {"n": len(calls), "latency": latency([r["latency_ms"] for r in calls]),
                              "failures": sum(not r["ok"] for r in calls), "input_tokens": sum(r["input_tokens"] for r in calls),
                              "output_tokens": sum(r["output_tokens"] for r in calls), "incremental_model_api_fee_usd": 0,
                              "total_economic_cost_usd": None},
              "limitations": freeze["config"]["known_gaps"]+["Split SD is case-mix variation, not generation-seed uncertainty",
                  "Structured field errors do not measure free-text factual hallucination", "Local CPU timings are not public-deployment load timings"],
              "human_generated_output_agreement": None, "held_out_memory_results": None}
    if args.expanded:
        result["analysis_version"] = "expanded_three_reviewer_v2"
        result["observation_origins"] = dict(Counter(r["observation_origin"]["kind"] for r in raw))
        result["limitations"].append("Expanded acceptance was recorded after the original results; original predictions are reused once and identified by source hashes")
    write_json(OUT / "analysis.json", result)
    write_json(OUT / "errors.json", errors)
    flat = []
    for summary in summaries:
        flat.append({k: v for k, v in summary.items() if not isinstance(v, (list, dict))} | summary["latency"])
    if flat:
        keys = list(dict.fromkeys(key for row in flat for key in row))
        with (OUT / "main_results.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=keys)
            writer.writeheader()
            writer.writerows(flat)
    def number(value, percent=False):
        return "--" if value is None else f"{value*(100 if percent else 1):.2f}"
    table = ["\\begin{tabular}{llrrrr}", "\\hline", "Task & Variant & $n$ & Exact (\\%) & Fold mean & Fold SD \\\\", "\\hline"]
    for row in summaries:
        if row["language"] == "all":
            table.append(f"{row['component'].capitalize()} & {row['variant']} & {row['n']} & {number(row['primary_micro'], True)} & {number(row['fold_mean'], True)} & {number(row['fold_sd'], True)} \\\\")
    table += ["\\hline", "\\end{tabular}"]
    generated = ROOT / ("submission/a4/paper/generated_expanded" if args.expanded else "submission/a4/paper/generated")
    generated.mkdir(parents=True, exist_ok=True)
    (generated / "main_results.tex").write_text("\n".join(table)+"\n", encoding="utf-8")
    dataset_counts = Counter((i["component"], i["language"]) for i in lookup.values())
    total = len(lookup)
    macros = {"ReviewedTestItems": total, "ExtractionItems": sum(i["component"] == "extraction" for i in lookup.values()),
              "AgentItems": sum(i["component"] == "agent" for i in lookup.values()), "ObservationCount": len(rows),
              "ExpectedObservations": len(expected), "ModelCallCount": len(calls), "FoldCount": freeze["config"]["folds"]}
    tex = [f"\\newcommand{{\\{key}}}{{{value}}}" for key, value in macros.items()]
    tex += [f"\\newcommand{{\\{component.capitalize()}{language.upper()}Items}}{{{dataset_counts[(component,language)]}}}"
            for component in ("extraction", "agent") for language in ("en", "ur", "ru")]
    (generated / "numbers.tex").write_text("\n".join(tex)+"\n", encoding="utf-8")
    selected = {(r["component"], r["variant"]): r for r in summaries if r["language"] == "all"}
    discussion = []
    if not complete:
        discussion.append("\\textbf{Build preview: inference is still running. This preview is not a final result or submission paper.}")
    for component, baseline, candidate in (("extraction", "E0", "E2"), ("agent", "A0", "A1")):
        base, cand = selected[(component, baseline)], selected[(component, candidate)]
        discussion.append(f"\\paragraph{{{component.capitalize()} comparison}} The recorded {candidate} pooled exact score is "
                          f"{number(cand['primary_micro'], True)}\\%, compared with {number(base['primary_micro'], True)}\\% for {baseline}. "
                          f"The corresponding evaluated condition sizes are {cand['n']} and {base['n']}. "
                          "These are selected component cases, not long-conversation memory probes.")
        if component == "extraction":
            discussion.append(f"E2 instruction detection has precision {number(cand.get('precision'), True)}\\%, "
                              f"recall {number(cand.get('recall'), True)}\\% and F1 {number(cand.get('f1'), True)}\\%. "
                              f"Its scope accuracy on actual instructions, requiring a detected instruction, is {number(cand.get('scope_accuracy'), True)}\\%, "
                              f"and code-resolved validity accuracy is {number(cand.get('resolved_validity_accuracy'), True)}\\%. "
                              "These secondary metrics distinguish a missed instruction from a strict phrase or field mismatch.")
    for key, contrast in contrasts.items():
        if contrast["difference"] is None:
            continue
        label = key.replace("_", " ").replace("minus", "versus")
        interval = contrast["ci95"]
        discussion.append(f"\\paragraph{{Paired contrast: {label}}} The scenario-averaged difference is "
                          f"{number(contrast['difference'], True)} percentage points, with a bootstrap interval "
                          f"[{number(interval[0], True)}, {number(interval[1], True)}] and exploratory sign-randomization "
                          f"$p={contrast['p_sign_flip']:.4g}$ across {contrast['logical_scenarios']} scenario groups. "
                          +( "The interval includes zero; it does not establish a direction of improvement."
                             if interval[0] <= 0 <= interval[1] else
                             "The interval describes the selected sample; no causal or population-wide language effect is established."))
    timing = result["model_calls"]["latency"]
    discussion.append(f"\\paragraph{{Performance}} There are {len(calls)} recorded model requests. "
                      f"The median request latency is {number(timing['median_ms']/1000 if timing['median_ms'] is not None else None)} seconds, "
                      f"and the 95th-percentile latency is {number(timing['p95_ms']/1000 if timing['p95_ms'] is not None else None)} seconds. "
                      f"The runtime logged {result['model_calls']['failures']} failed requests. "
                      "These measurements include local CPU and queue effects during development, not a controlled public-load test. "
                      "The incremental model API fee is zero; total economic cost remains unmeasured.")
    (generated / "result_discussion.tex").write_text("\n\n".join(discussion)+"\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("status", "observations", "expected_observations", "error_counts", "model_calls")}, indent=2))


if __name__ == "__main__":
    main()
