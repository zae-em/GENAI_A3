"""Read saved memory-module progress without making a model request."""
import json
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone

from app.core.config import ROOT
from eval.common import read_jsonl, sha
from scripts.memory_module_paths import active_memory_module


def main():
    active = active_memory_module()
    study_path = ROOT / active["study"]
    study = json.loads(study_path.read_text(encoding="utf-8"))
    items = [r for r in read_jsonl(ROOT / "data/available_eval/dev/memory.jsonl") if r["id"] in study["registered_items"]]
    expected = sum(len(i["probes"]) for i in items)*(1+(len(study["conditions"])-1)*len(study["summary_seeds"]))
    path = ROOT / active["journal"]
    records = []
    if path.exists():
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
            records = [(json.loads(k), json.loads(v)) for k, v in db.execute("SELECT key,result FROM record ORDER BY key")]
    probes = [v for k, v in records if k[0] == "probe"]
    call_path = ROOT / active["calls"]
    calls = []
    if call_path.exists():
        with closing(sqlite3.connect(call_path.as_uri()+"?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            calls = [dict(r) for r in db.execute("SELECT id,created_at,purpose,latency_ms,ok,error FROM model_calls ORDER BY id")]
    value = {"checked_at": datetime.now(timezone.utc).isoformat(), "study_sha256": sha(study_path),
             "status": "complete_capture" if len(probes) == expected else "capture_in_progress",
             "observations": len(probes), "expected_observations": expected,
             "by_language_condition": dict(Counter(r["language"]+"/"+r["condition"] for r in probes)),
             "preparations_completed": dict(Counter(k[0] for k, v in records if k[0] in {"summary", "ledger"})),
             "preparation_errors": dict(Counter(v["error"] for k, v in records if k[0] in {"summary", "ledger"} and v["error"])),
             "actual_new_model_calls": len(calls), "actual_calls_by_purpose": dict(Counter(r["purpose"] for r in calls)),
             "last_completed_call": calls[-1] if calls else None,
             "held_out_results": False, "original_full_study_complete": False}
    out = ROOT / active["out"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "progress.json").write_text(json.dumps(value, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(value, indent=2))


if __name__ == "__main__":
    main()
