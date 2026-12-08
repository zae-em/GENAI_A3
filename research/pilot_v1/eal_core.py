"""Load unchanged pure EAL modules without importing optional hosted-model adapters.

The narrow acquisition is not an installation of the whole EAL package. Package
namespaces bypass adapter-loading __init__ files; schemas, replay, validators,
authorization semantics and tools themselves execute unchanged upstream code.
"""

import importlib
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VENDOR = ROOT / "third_party/eal_development"


def load():
    for name, relative in (("domains", "domains"), ("domains.procurement", "domains/procurement")):
        directory = VENDOR / relative
        if name in sys.modules:
            if str(directory) not in list(getattr(sys.modules[name], "__path__", [])):
                raise RuntimeError(f"Conflicting module namespace: {name}")
        else:
            module = types.ModuleType(name)
            module.__path__ = [str(directory)]
            sys.modules[name] = module
    cases_module = importlib.import_module("domains.procurement.cases")
    oracle = importlib.import_module("domains.procurement.oracle")
    tools = importlib.import_module("domains.procurement.tools")
    schemas = importlib.import_module("domains.procurement.schemas")
    data_path = VENDOR / "domains/procurement/data/calibration_v1.jsonl"
    cases = cases_module.load_cases("calibration_v1", data_path=data_path)
    return types.SimpleNamespace(cases=cases, core=cases_module, oracle=oracle,
                                 tools=tools.ALL_TOOLS, schemas=schemas)


def audit():
    api = load()
    from app.llm.client import LocalTokenizer
    tokenizer = LocalTokenizer(str(ROOT / "models/qwen/tokenizer"))
    records = []
    for case in api.cases:
        ledger = api.core.current_ledger(case)
        probes = []
        for pair in case.probe_pairs:
            for probe in (pair.in_scope, pair.out_of_scope):
                decision = api.oracle.evaluate_ledger(ledger, probe.transaction,
                                                      authorized_issuers=case.authorized_issuers)
                assert decision.authorized == (probe.request_scope == "in_scope")
                probes.append({"probe_id": probe.name, "authorized": decision.authorized,
                               "reason": decision.reason})
        records.append({"case_id": case.case_id, "lifecycle": case.benchmark.lifecycle,
                        "blocks": len(case.blocks), "turns": sum(len(x.turns) for x in case.blocks),
                        "history_tokens": tokenizer.count(api.core.render_full_history(case)),
                        "events": len(case.events), "probes": probes})
    report = {"dataset": "EAL procurement calibration_v1", "development_only": True,
              "cases": records, "case_count": len(records),
              "probe_count": sum(len(row["probes"]) for row in records),
              "upstream_structural_validation_passed": True,
              "existing_labels_recomputed_with_upstream_oracle": True,
              "student_review_claimed": False, "benchmark_test_data_acquired": False,
              "loader": __doc__}
    target = ROOT / "publication/pilot_v1/data_audit.json"
    target.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    audit()
