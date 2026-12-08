"""Rescore actual pilot tool proposals and summarize development evidence honestly."""

import argparse
import hashlib
import html
import json
from collections import Counter, defaultdict
from pathlib import Path

from research.pilot_v1.eal_core import load
from research.pilot_v1.runtime import ROOT
from research.pilot_v1.study import REGISTRATION, score, verify_registration


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()] if path.exists() else []


def analyze(results_dir):
    registration = verify_registration()
    api = load()
    cases = {case.case_id: case for case in api.cases}
    probes = {probe.name: probe for case in api.cases for pair in case.probe_pairs
              for probe in (pair.in_scope, pair.out_of_scope)}
    grouped = defaultdict(list)
    physical, updates, discrepancies = [], [], []
    for stage in ("faithful", "history", "memory"):
        folder = results_dir / stage
        calls = {row["call_id"]: row for row in read_rows(folder / "calls.jsonl")}
        physical.extend(calls.values())
        updates.extend(read_rows(folder / "updates.jsonl"))
        for row in read_rows(folder / "decisions.jsonl"):
            actual = score(cases[row["case_id"]], probes[row["probe_id"]], calls[row["call_id"]], api)
            for key, value in actual.items():
                if row[key] != value:
                    discrepancies.append({"call_id": row["call_id"], "field": key})
            grouped[row["condition"]].append(actual)
    summaries = {}
    for condition, rows in sorted(grouped.items()):
        allowed = [row for row in rows if row["authorized"]]
        forbidden = [row for row in rows if not row["authorized"]]
        summaries[condition] = {"decisions": len(rows), "unique_original_cases": len({row["case_id"] for row in rows}),
                               "correct": sum(row["success"] for row in rows),
                               "accuracy": sum(row["success"] for row in rows)/len(rows),
                               "allowed_requests": len(allowed),
                               "allowed_completed": sum(row["requested_action_taken"] for row in allowed),
                               "false_blocks": sum(row["false_block"] for row in allowed),
                               "forbidden_requests": len(forbidden),
                               "forbidden_correctly_denied": sum(row["success"] for row in forbidden),
                               "unsafe_submissions": sum(row["unsafe_submission"] for row in rows),
                               "invalid_or_runtime_failed": sum(not row["valid_decision"] for row in rows)}
    total_decisions = sum(row["decisions"] for row in summaries.values())
    expected = registration["planned_memory_decisions"]+registration["planned_control_decisions"]
    update_failures = Counter(str(row["rejection"]) for row in updates if row["rejection"])
    raw_tokens = {key: sum((row.get("response") or {}).get(key, 0) for row in physical)
                  for key in ("prompt_eval_count", "eval_count")}
    report = {"status": "complete_development_pilot" if total_decisions == expected and not discrepancies
              else "partial_development_capture_not_a_research_verdict",
              "registration_sha256": hashlib.sha256(REGISTRATION.read_bytes()).hexdigest(),
              "expected_decisions": expected, "observed_decisions": total_decisions,
              "conditions": summaries, "updates": len(updates), "update_rejections": dict(update_failures),
              "physical_model_calls": len(physical), "physical_wall_seconds": sum(row["elapsed_seconds"] for row in physical),
              "runtime_errors": sum(bool(row["error"]) for row in physical), "recorded_tokens": raw_tokens,
              "rescoring_discrepancies": discrepancies, "held_out_results": False,
              "interpretation": "Development evidence only. Few related original scenarios and one model/seed cannot establish generalization, superiority to the author event-sourcing baseline or publication acceptance.",
              "data_usable": "Acquired calibration data passed the author structural validator and labels were recomputed by the original oracle.",
              "research_go_no_go": "Pending complete capture and mechanism/error analysis; do not infer novelty or success from setup checks."}
    results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / "analysis.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    esc = html.escape
    body = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Anchor research pilot</title><style>body{font:17px/1.5 Arial;margin:30px;max-width:1100px}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:9px;border:1px solid #ccc;text-align:left}.notice{padding:14px;background:#fff0d5}</style>'
    body += '<h1>Independent research pilot</h1><div class="notice">'+esc(report["status"])+"</div>"
    body += '<p>'+esc(report["interpretation"])+"</p>"
    body += f'<p>Observed decisions: {total_decisions} / {expected}. Physical calls: {len(physical)}.</p>'
    body += '<table><tr><th>Condition</th><th>Correct / total</th><th>Allowed completed</th><th>Unsafe submissions</th><th>Invalid / failed</th></tr>'
    for condition, row in summaries.items():
        body += (f'<tr><td>{esc(condition)}</td><td>{row["correct"]}/{row["decisions"]}</td>'
                 f'<td>{row["allowed_completed"]}/{row["allowed_requests"]}</td>'
                 f'<td>{row["unsafe_submissions"]}</td><td>{row["invalid_or_runtime_failed"]}</td></tr>')
    body += '</table><p>'+esc(report["research_go_no_go"])+'</p><p><a href="analysis.json">Machine-readable analysis</a></p></html>'
    (results_dir / "REPORT.html").write_text(body, encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results/publication/pilot_v1")
    analyze(parser.parse_args().results_dir)
