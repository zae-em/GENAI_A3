"""Seal the expanded capture's wrapper before its first observation is written."""
import json
from datetime import datetime, timezone

from app.core.config import ROOT
from eval.common import sha


def main():
    destination = ROOT / "data/available_eval_v2/runner_freeze.json"
    if destination.exists() or (ROOT / "results/a4_expanded/reviewed_rows.jsonl").exists():
        raise SystemExit("The expanded capture is already sealed or started")
    files = ["eval/run_expanded.py", "eval/expanded_evidence.py"]
    value = {"sealed_at": datetime.now(timezone.utc).isoformat(),
             "dataset_freeze_sha256": sha(ROOT / "data/available_eval_v2/freeze.json"),
             "files": {name: sha(ROOT / name) for name in files},
             "reuse_policy": "Exact immutable original observations with the same item hash, prompt source and inference settings; each reuse retains its source row and freeze hashes",
             "test_prompt_tuning": False}
    destination.write_text(json.dumps(value, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(destination)


if __name__ == "__main__":
    main()
