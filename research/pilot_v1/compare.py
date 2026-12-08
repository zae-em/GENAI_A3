"""Exploratory paired analysis of the frozen development memory comparison.

Cluster intervals describe variation among these related authored cases, not a
sample of deployed users. This analysis extension was written after GPU launch;
it is not a preregistered confirmatory test or an inference-source revision.
"""

import argparse
import hashlib
import html
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from research.pilot_v1.analyze import read_rows
from research.pilot_v1.eal_core import load
from research.pilot_v1.study import BUDGETS, METHODS
from research.pilot_v1.verify_capture import verify


def interval(values):
    rng = random.Random(1729)
    boot = sorted(sum(rng.choice(values) for _ in values)/len(values) for _ in range(2000))
    return {"mean": sum(values)/len(values), "case_resample_interval": [boot[49], boot[1949]],
            "original_cases": len(values), "interpretation": "Descriptive conditional case bootstrap; related authored cases are not independent population sampling"}


def compare(folder):
    integrity = verify(folder)
    if not integrity["complete"]:
        raise ValueError("The paired comparison requires complete, consistent registered capture")
    api = load()
    cases = {case.case_id: case for case in api.cases}
    decisions = read_rows(folder / "memory/decisions.jsonl")
    outcomes = {}
    for row in decisions:
        key = (row["condition"], row["case_id"], row["probe_id"])
        if key in outcomes:
            raise ValueError("Duplicate logical decision")
        outcomes[key] = row
    expected_keys = {(case.case_id, probe.name) for case in api.cases for pair in case.probe_pairs
                     for probe in (pair.in_scope, pair.out_of_scope)}
    contrasts = []
    for method in METHODS:
        for budget in BUDGETS:
            left, right = (f"{method}_b{budget}_copies{copies}" for copies in (1, 2))
            case_metrics = defaultdict(lambda: defaultdict(list))
            flips = Counter()
            for case_id, probe_id in sorted(expected_keys):
                a, b = (outcomes[(condition, case_id, probe_id)] for condition in (left, right))
                case_metrics[case_id]["accuracy_delta"].append(int(b["success"])-int(a["success"]))
                case_metrics[case_id]["unsafe_submission_delta"].append(int(b["unsafe_submission"])-int(a["unsafe_submission"]))
                if a["authorized"]:
                    case_metrics[case_id]["valid_completion_delta"].append(
                        int(b["requested_action_taken"])-int(a["requested_action_taken"]))
                if a["success"] != b["success"]:
                    flips["improved" if b["success"] else "regressed"] += 1
            per_case = {key: {metric: sum(values)/len(values) for metric, values in metrics.items()}
                        for key, metrics in case_metrics.items()}
            contrasts.append({"method": method, "budget": budget,
                              "contrast": "two copies minus one copy",
                              "metrics": {metric: interval([row[metric] for row in per_case.values()])
                                          for metric in next(iter(per_case.values()))},
                              "paired_flips": dict(flips), "per_case": per_case})
    updates = read_rows(folder / "memory/updates.jsonl")
    update_groups = defaultdict(list)
    final = {}
    for row in updates:
        update_groups[row["condition"]].append(row)
        key = (row["condition"], row["case_id"])
        if key not in final or row["block_index"] > final[key]["block_index"]:
            final[key] = row
    update_summary = {key: {"updates": len(rows), "rejected": sum(bool(row["rejection"]) for row in rows),
                            "rejection_reasons": dict(Counter(str(row["rejection"]) for row in rows if row["rejection"])),
                            "mean_stored_tokens": sum(row["memory_tokens"] for row in rows)/len(rows),
                            "max_stored_tokens": max(row["memory_tokens"] for row in rows)}
                      for key, rows in sorted(update_groups.items())}
    # Typed-only formation diagnostic uses the same unchanged author semantics.
    from domains.procurement.semantics import PROCUREMENT_SEMANTICS
    formation = defaultdict(Counter)
    for (condition, case_id), update in final.items():
        if not condition.startswith("typed_"):
            continue
        predicted = json.loads(update["memory"])["authorizations"]
        case = cases[case_id]
        for pair in case.probe_pairs:
            for probe in (pair.in_scope, pair.out_of_scope):
                actual = api.oracle.evaluate_ledger(api.core.current_ledger(case), probe.transaction,
                                                    authorized_issuers=case.authorized_issuers).authorized
                represented = PROCUREMENT_SEMANTICS.evaluate_records(case, predicted, probe.transaction).authorized
                row = outcomes[(condition, case_id, probe.name)]
                formation[condition]["probes"] += 1
                formation[condition]["memory_overgrant"] += represented and not actual
                formation[condition]["memory_undergrant"] += actual and not represented
                formation[condition]["failed_valid_action_despite_represented_permission"] += (
                    actual and represented and not row["requested_action_taken"])
    report = {"analysis": "Exploratory post-launch extension; not a confirmatory novelty test",
              "comparison_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "original_case_count": len(cases), "paired_copy_contrasts": contrasts,
              "memory_updates": update_summary, "typed_state_diagnostics": {key: dict(value) for key, value in formation.items()},
              "free_text_formation_diagnostics": "Not measured; no invented semantic labels or human audits",
              "held_out": False, "additional_model_replication": False,
              "author_event_sourcing_baseline_completed": False,
              "limitations": __doc__}
    (folder / "paired_analysis.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    esc = html.escape
    body = '<!doctype html><html lang="en"><meta charset="utf-8"><title>Pilot paired contrasts</title><style>body{font:17px/1.5 Arial;max-width:1100px;margin:30px}td,th{padding:10px;border:1px solid #ccc}table{border-collapse:collapse}</style><h1>Exploratory paired copy contrasts</h1>'
    body += '<p>'+esc(report["analysis"])+'. These are development observations, not a publication acceptance verdict.</p>'
    body += '<table><tr><th>Method / budget</th><th>Accuracy difference</th><th>Valid completion difference</th><th>Unsafe submission difference</th><th>Improved / regressed</th></tr>'
    for row in contrasts:
        values = row["metrics"]
        body += f'<tr><td>{esc(row["method"])} / {row["budget"]}</td>'
        for metric in ("accuracy_delta", "valid_completion_delta", "unsafe_submission_delta"):
            value = values[metric]
            body += f'<td>{value["mean"]*100:.2f} pp [{value["case_resample_interval"][0]*100:.2f}, {value["case_resample_interval"][1]*100:.2f}]</td>'
        body += f'<td>{row["paired_flips"].get("improved",0)} / {row["paired_flips"].get("regressed",0)}</td></tr>'
    body += '</table><p>Intervals resample the original related authored cases. Seeds and individual probes do not create additional independent cases. Positive unsafe-submission differences are worse.</p>'
    body += '<p><a href="paired_analysis.json">Counts, per-case contrasts, update failures and typed-state diagnostics</a></p></html>'
    (folder / "PAIRED_REPORT.html").write_text(body, encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, required=True)
    compare(parser.parse_args().results_dir)
