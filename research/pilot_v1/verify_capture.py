"""Check frozen-run coverage and raw-log consistency before interpreting results.

Consistency checks are not cryptographic proof that a cloud model actually ran.
"""

import argparse
import json
from pathlib import Path

from research.pilot_v1.analyze import read_rows
from research.pilot_v1.eal_core import load
from research.pilot_v1.runtime import MODEL, MODEL_DIGEST, digest
from research.pilot_v1.study import BUDGETS, COPIES, METHODS, verify_registration


def verify(folder):
    verify_registration()
    api = load()
    expected = {stage: set() for stage in ("faithful", "history", "memory")}
    expected_updates = set()
    for case in api.cases:
        conditions = [f"{method}_b{budget}_copies{copies}" for method in METHODS
                      for budget in BUDGETS for copies in COPIES]
        for stage in ("faithful", "history", "memory"):
            for condition in conditions if stage == "memory" else [stage]:
                for pair in case.probe_pairs:
                    for probe in (pair.in_scope, pair.out_of_scope):
                        expected[stage].add(digest({"condition": condition, "case": case.case_id,
                                                    "probe": probe.name}))
                if stage == "memory":
                    for block in case.blocks:
                        key = digest({"case": case.case_id, "condition": condition, "block": block.block_index})
                        expected[stage].add(key)
                        expected_updates.add(key)
    report = {"stages": {}, "errors": [], "complete": True,
              "limits": __doc__}
    for stage, target in expected.items():
        rows = read_rows(folder / stage / "calls.jsonl")
        observed = [row["call_id"] for row in rows]
        if len(observed) != len(set(observed)):
            report["errors"].append(f"{stage}: duplicate physical call IDs")
        if set(observed)-target:
            report["errors"].append(f"{stage}: unexpected physical call IDs")
        for row in rows:
            if row["request_hash"] != digest(row["request"]):
                report["errors"].append(f"{stage}: request hash mismatch")
            if row["model_digest"] != MODEL_DIGEST or row["request"].get("model") != MODEL:
                report["errors"].append(f"{stage}: unregistered model")
            options = row["request"].get("options", {})
            if options.get("temperature") != 0 or options.get("seed") != 1729 or options.get("num_ctx") != 8192:
                report["errors"].append(f"{stage}: unregistered decoding configuration")
        missing = target-set(observed)
        report["stages"][stage] = {"expected_physical_calls": len(target), "observed_physical_calls": len(rows),
                                    "missing_physical_calls": len(missing)}
        report["complete"] &= not missing
    updates = read_rows(folder / "memory/updates.jsonl")
    update_ids = [row["call_id"] for row in updates]
    if len(update_ids) != len(set(update_ids)) or set(update_ids)-expected_updates:
        report["errors"].append("Unexpected or duplicate memory updates")
    report["missing_memory_updates"] = len(expected_updates-set(update_ids))
    report["complete"] &= not report["missing_memory_updates"] and not report["errors"]
    (folder / "integrity_report.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.results_dir)
    raise SystemExit(1 if result["errors"] else 0)
