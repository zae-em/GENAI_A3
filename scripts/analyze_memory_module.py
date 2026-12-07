"""Rescore the accepted-development calibration from shared files, without models or private DBs."""
import argparse
import csv
import io
import json
import re
from collections import Counter
from datetime import datetime, timezone
from statistics import mean, stdev

from eval.common import read_jsonl, sha
from eval.memory_module_bounded import (
    OUT,
    STUDY,
    baseline_rows,
    selected_items,
    validate_rows,
    verify,
)
from eval.metrics import latency


def basic_summary_schema(content):
    try:
        body = json.loads(content)
    except (TypeError, ValueError):
        return False
    return (isinstance(body, dict) and set(body) == {"entries"} and isinstance(body["entries"], list)
            and all(isinstance(entry, dict) and set(entry) == {"source_turn", "text"}
                    and type(entry["source_turn"]) is int and entry["source_turn"] >= 0
                    and isinstance(entry["text"], str) and bool(entry["text"].strip()) for entry in body["entries"]))


def lexical_summary_audit(items, preparations):
    """Limited text checks against the cited source turn; not semantic gold labels."""
    lookup = {i["id"]: i for i in items}
    email = re.compile(r"[A-Za-z0-9_.+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
    cjk = re.compile(r"[\u4e00-\u9fff]")
    result = {lang: {"preparations": 0, "entries": 0, "entries_with_new_email": 0,
                     "entries_with_new_cjk_characters": 0} for lang in {i["language"] for i in items}}
    for row in preparations:
        key = row["key"]
        if key[0] != "summary" or row["error"] is not None:
            continue
        item = lookup[key[1]]
        group = result[item["language"]]
        group["preparations"] += 1
        for entry in row["value"]["entries"]:
            source = item["history"][entry["source_turn"]]["content"]
            group["entries"] += 1
            group["entries_with_new_email"] += bool(set(email.findall(entry["text"]))-set(email.findall(source)))
            group["entries_with_new_cjk_characters"] += bool(set(cjk.findall(entry["text"]))-set(cjk.findall(source)))
    return {"by_language": result,
            "unit": "condition/seed preparation; identical summary requests can replay one generation",
            "interpretation": "Lexical email and script novelty relative to the cited turn only; not a semantic hallucination rate"}


def analyse(items, observations, study, preparations, calls, responses):
    sources = {r["item_id"]+"/"+r["probe_id"]: r for r in baseline_rows(items)}
    expected = validate_rows(observations, items, study, sources)
    groups = []
    for language in study["languages"]:
        count = sum(len(i["probes"]) for i in items if i["language"] == language)
        for condition in study["conditions"]:
            rows = [r for r in observations if r["language"] == language and r["condition"] == condition]
            seeds = [1] if condition == "M0" else study["summary_seeds"]
            per_seed = []
            for seed in seeds:
                selected = [r for r in rows if r["seed"] == seed]
                per_seed.append({"seed": seed, "n": len(selected), "expected": count,
                                 "accuracy": mean(r["correct"] for r in selected) if len(selected) == count else None})
            rates = [r["accuracy"] for r in per_seed if r["accuracy"] is not None]
            groups.append({"language": language, "condition": condition, "scenario_versions": sum(i["language"] == language for i in items),
                           "seeds": seeds, "n": len(rows), "expected": count*len(seeds),
                           "correct": sum(r["correct"] for r in rows), "errors": sum(bool(r["error"]) for r in rows),
                           "mean": mean(rates) if len(rates) == len(seeds) else None,
                           "sd": stdev(rates) if len(rates) == len(seeds) and len(rates) > 1 else None,
                           "per_seed": per_seed})
    raw_summaries = [r for r in responses if r["purpose"] == "compaction"]
    returned_summaries = [r for r in raw_summaries if r["response"] is not None]
    summary_preps = [r for r in preparations if r["key"][0] == "summary"]
    complete = len(observations) == expected
    raw_consistent = len(calls) == len(responses) and all(
        call["purpose"] == response["purpose"] and call["prompt_version"] == response["prompt_version"]
        and call["ok"] is (response["error_class"] is None) for call, response in zip(calls, responses, strict=False))
    if complete and not raw_consistent:
        raise ValueError("Actual call logs and durable raw-response records differ; inspect before publishing a final calibration")
    if len({r["request_sha256"] for r in responses}) != len(responses) or any(r["study_sha256"] != sha(STUDY) for r in responses):
        raise ValueError("Raw responses contain another study or duplicate request")
    return {"status": "complete_development_calibration" if complete else "incomplete_development_calibration",
            "observations": len(observations), "expected_observations": expected, "rows": groups,
            "reused_m0_observations": sum(r["condition"] == "M0" for r in observations),
            "wrong_observations_including_errors": sum(not r["correct"] for r in observations),
            "failed_by_authored_reference_type": dict(Counter(r["failure_type"] for r in observations if not r["correct"])),
            "runtime_error_classes": dict(Counter(r["error"] for r in observations if r["error"])),
            "summary_preparation_attempts": len(summary_preps),
            "summary_preparation_errors": dict(Counter(r["error"] for r in summary_preps if r["error"])),
            "raw_compaction_calls": len(raw_summaries), "returned_compaction_responses": len(returned_summaries),
            "returned_summary_basic_schema_valid": sum(basic_summary_schema(r["response"]["message"].get("content")) for r in returned_summaries),
            "raw_compaction_cap_hits": sum(bool(r["response"]["cap_hit"]) for r in returned_summaries),
            "summary_semantic_hallucination_measured": False,
            "summary_lexical_checks": lexical_summary_audit(items, preparations),
            "new_model_calls": len(calls), "raw_call_sequence_consistent": raw_consistent,
            "performance_new_calls_only": {purpose: dict(latency([r["latency_ms"] for r in calls if r["purpose"] == purpose]),
                 failures=sum(not r["ok"] for r in calls if r["purpose"] == purpose),
                 input_tokens=sum(r["input_tokens"] for r in calls if r["purpose"] == purpose),
                 output_tokens=sum(r["output_tokens"] for r in calls if r["purpose"] == purpose))
                 for purpose in sorted({r["purpose"] for r in calls})},
            "metered_model_api_fee_per_new_request": 0.0 if study["configuration"]["runtime"] == "ollama" else None,
            "unmeasured_economic_costs": ["equipment", "electricity", "internet", "hosting"],
            "held_out_results": False, "original_model_gate_waived": False, "original_study_complete": False,
            "inferential_language_effect_or_pilot_size_claim": False,
            "summary_bounds": study.get("summary_bounds", {}),
            "development_revision_feedback": study.get("development_feedback"),
            "limitations": study["limitations"]+["Basic output-schema validity is not factual faithfulness or a semantic hallucination measure",
                  "The bounded revision followed an observed development truncation; it is not prospective held-out confirmation"]}


def outputs(result):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["language", "condition", "scenario_versions", "condition_runs", "observations", "expected", "correct", "runtime_errors", "mean", "sd"])
    for row in result["rows"]:
        writer.writerow([row["language"], row["condition"], row["scenario_versions"], len(row["seeds"]),
                         row["n"], row["expected"], row["correct"], row["errors"], row["mean"], row["sd"]])
    (OUT / "main_results.csv").write_text(buffer.getvalue(), encoding="utf-8", newline="\n")
    target = STUDY.parents[2] / "submission/a4/paper/generated_memory/module_experiment.tex"
    target.parent.mkdir(parents=True, exist_ok=True)
    if result["status"] != "complete_development_calibration":
        end = chr(92)*2
        study = json.loads(STUDY.read_text(encoding="utf-8"))
        cfg = study["configuration"]
        lines = [f"This is an incomplete development checkpoint: {result['observations']} of {result['expected_observations']} planned observations are saved. "
                 "The remaining observations are pending, not zeros or successes. No final bilingual result or held-out memory claim is made. "
                 f"The preselected English/Urdu story uses a {cfg['memory_budget']}-token retained-memory budget, "
                 f"a common recent window of {cfg['keep_last_turns']} turns and the registered summary seeds. "
                 "M0 reuses identical full-history predictions; M1 retains a summary and M2 adds the complete active ledger. "
                 "The earlier truncation failure is preserved separately.",
                 r"\begin{table}[t]\centering\small",
                 r"\caption{INCOMPLETE development memory checkpoint. A mean is shown only when all registered runs for that cell are saved. Pending cells are not final scores.}",
                 r"\begin{tabular}{llrrr}\toprule", "Lang. & Mode & Saved/planned & Mean (\\%) & SD (pp) "+end, r"\midrule"]
        for row in result["rows"]:
            avg = "--" if row["mean"] is None else f"{100*row['mean']:.2f}"
            sd = "--" if row["sd"] is None else f"{100*row['sd']:.2f}"
            lines.append(f"{row['language']} & {row['condition']} & {row['n']}/{row['expected']} & {avg} & {sd} "+end)
        lines += [r"\bottomrule\end{tabular}\end{table}", "These are previously inspected development versions; no population language effect or original pilot is established."]
        text = "\n".join(lines)+"\n"
    else:
        end = chr(92)*2
        study = json.loads(STUDY.read_text(encoding="utf-8"))
        cfg, bounds = study["configuration"], study["summary_bounds"]
        lines = [f"The separate bilingual development module uses the first matching accepted English/Urdu story by identifier. "
                 f"It retains a common recent window of {cfg['keep_last_turns']} turns and a {cfg['memory_budget']}-token memory budget. "
                 f"M0 reuses {result['reused_m0_observations']} identical full-history answers with per-row provenance. "
                 f"M1 retains a summary; M2 adds the complete code-rendered active ledger. "
                 f"The {len(study['summary_seeds'])} summary seeds vary generation while probe decoding and option order remain fixed.",
                 f"A preserved earlier development attempt hit its output cap and returned truncated JSON. "
                 f"The separately registered revision limits summaries to {bounds['entries']} source-linked entries, "
                 f"{bounds['characters_per_entry']} characters per entry and {bounds['generation_tokens']} generation tokens. "
                 "This is a development adaptation; its results do not validate a held-out model or supply the original pilot.",
                 "Retained source clocks, summary text, derived periods and the ledger all count toward the memory budget. "
                 "The complete ledger is reserved first, then summary tail entries are pruned until the same retained entries fit all planned clocks. "
                 "Expired facts are not restored from discarded source text at probe time. "
                 "The experimental ledger automatically confirms validated AI extraction to expose its errors; the product requires human confirmation. "
                 "Identical complete summary requests replay their captured response, including a saved failure; this is not an independent second inference.",
                 r"\begin{table}[t]\centering\small",
                 r"\caption{Bilingual development memory module. Mean/SD are over summary seeds; M0 reuses the identical recorded requests once. This is not held-out evidence.}",
                 r"\begin{tabular}{llrrrr}\toprule", "Lang. & Mode & Probes & Mean (\\%) & SD (pp) & Errors "+end, r"\midrule"]
        for row in result["rows"]:
            avg = "--" if row["mean"] is None else f"{100*row['mean']:.2f}"
            sd = "--" if row["sd"] is None else f"{100*row['sd']:.2f}"
            lines.append(f"{row['language']} & {row['condition']} & {row['n']} & {avg} & {sd} & {row['errors']} "+end)
        lines += [r"\bottomrule\end{tabular}\end{table}",
                  "The preselected matched development story was previously inspected. It is engineering calibration, not an independent test or an estimate of a population language effect. The original model gate is not waived. "
                  f"All {result['observations']} planned observations, including {result['wrong_observations_including_errors']} wrong outcomes, remain in the denominator. "
                  "Budget, raw response, cap-hit and timing evidence is shared separately. No semantic-summary hallucination score is claimed."]
        for language in study["languages"]:
            modes = {row["condition"]: row for row in result["rows"] if row["language"] == language}
            change = 100*(modes["M2"]["mean"]-modes["M1"]["mean"])
            lines.append(f"For {language}, adding the ledger changes the mean by {change:+.2f} percentage points relative to summary alone. "
                         "This describes this development story and these captured summary seeds; it is not a significance test or evidence about all speakers.")
        timings = result["performance_new_calls_only"]
        lines.append(f"The module made {result['new_model_calls']} new physical model calls, "
                     f"of which {sum(row['failures'] for row in timings.values())} failed. "
                     "Replayed requests and reused M0 answers are excluded from this physical-call count. "
                     + " Median wall-clock seconds by call purpose: "
                     + "; ".join(f"{purpose} {row['median_ms']/1000:.2f}" for purpose, row in timings.items())
                     + ". These are measurements on the local CPU, not a public-load benchmark. "
                     "Local metered model API fee is zero; equipment, electricity, internet and hosting costs are unmeasured. "
                     "A summary timeout propagates to every affected question and can be replayed across conditions. "
                     "Such failures are included in accuracy and seed variation; a language-score difference must not be interpreted as an intrinsic language ability difference.")
        lexical = result["summary_lexical_checks"]["by_language"]
        lines.append(f"A code audit flags {sum(v['entries_with_new_email'] for v in lexical.values())} retained entries with an email absent from the cited source turn, "
                     f"and {sum(v['entries_with_new_cjk_characters'] for v in lexical.values())} with new CJK characters. "
                     "These counts include condition preparations that can reuse a generation. They check lexical support and script drift, not semantic faithfulness; no additional human-summary rating is invented.")
        text = "\n".join(lines)+"\n"
    target.write_text(text, encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    study = verify()
    inputs = ["observations.jsonl", "preparations.jsonl", "model_calls.jsonl", "responses.jsonl"]
    saved = {name: read_jsonl(OUT / name) if (OUT / name).exists() else [] for name in inputs}
    result = analyse(selected_items(), saved[inputs[0]], study, saved[inputs[1]], saved[inputs[2]], saved[inputs[3]])
    if result["status"] != "complete_development_calibration" and not args.allow_partial:
        raise SystemExit("Development calibration is not complete; --allow-partial is only for an explicit progress snapshot")
    preparation_export_pending = not (OUT / "preparations.jsonl").exists()
    result["preparation_export_pending"] = preparation_export_pending
    if preparation_export_pending:
        # The frozen runner exports preparations only on complete capture.
        # Missing exported records are unknown here, never zero attempts/errors.
        result["summary_preparation_attempts"] = None
        result["summary_preparation_errors"] = None
        result["summary_lexical_checks"] = None
    result.update(checked_at=datetime.now(timezone.utc).isoformat(), study_sha256=sha(STUDY),
                  shared_input_sha256={name: sha(OUT / name) for name in inputs if (OUT / name).exists()})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "scored.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8", newline="\n")
    outputs(result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
