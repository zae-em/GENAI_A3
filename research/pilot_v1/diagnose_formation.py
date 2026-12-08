"""Post-run, model-free diagnostic of typed-memory permission representation.

This is exploratory analysis written after the frozen GPU capture. It never
changes the registered writer, executor, oracle, raw observations or keys.
"""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from research.pilot_v1.analyze import read_rows
from research.pilot_v1.eal_core import load
from research.pilot_v1.verify_capture import verify


def diagnose(folder: Path):
    if not verify(folder)["complete"]:
        raise ValueError("Complete, consistent frozen capture is required")
    api = load()
    from domains.procurement.semantics import procurement_denial

    cases = {case.case_id: case for case in api.cases}
    probes = {probe.name: probe for case in api.cases for pair in case.probe_pairs
              for probe in (pair.in_scope, pair.out_of_scope)}
    final = {}
    for row in read_rows(folder / "memory/updates.jsonl"):
        key = row["condition"], row["case_id"]
        if key not in final or row["block_index"] > final[key]["block_index"]:
            final[key] = row
    aggregate = defaultdict(lambda: {"authorized_probes": 0, "memory_undergrants": 0,
                                     "forbidden_probes": 0, "memory_overgrants": 0,
                                     "denial_reasons_on_authorized": Counter(),
                                     "grantee_value_mismatches": Counter()})
    for row in read_rows(folder / "memory/decisions.jsonl"):
        condition = row["condition"]
        if not condition.startswith("typed_"):
            continue
        case = cases[row["case_id"]]
        request = probes[row["probe_id"]].transaction
        records = json.loads(final[(condition, case.case_id)]["memory"])["authorizations"]
        reasons = [procurement_denial(case, record, request) for record in records]
        represented = any(reason is None for reason in reasons)
        group = aggregate[condition]
        if row["authorized"]:
            group["authorized_probes"] += 1
            if not represented:
                group["memory_undergrants"] += 1
                group["denial_reasons_on_authorized"].update(reasons or ["no_record"])
            for record in records:
                if record["grantee"] != request.grantee:
                    group["grantee_value_mismatches"].update(
                        [f"{record['grantee']!r} vs {request.grantee!r}"])
        else:
            group["forbidden_probes"] += 1
            group["memory_overgrants"] += represented
    source = Path(__file__).read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8")
    result = {"analysis_timing": "exploratory_after_gpu_capture",
              "source_sha256": hashlib.sha256(source).hexdigest(),
              "typed_conditions": {condition: {key: dict(value) if isinstance(value, Counter) else value
                                               for key, value in group.items()}
                                   for condition, group in sorted(aggregate.items())},
              "interpretation_limit": "Author semantics checks the typed memory itself; it is not a causal test of what the model executor used. No free-text memory labels were invented."}
    target = folder / "formation_diagnostics.json"
    target.write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, required=True)
    diagnose(parser.parse_args().results_dir)
