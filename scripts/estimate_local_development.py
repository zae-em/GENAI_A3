"""Estimate remaining development compute from measured cold and cached calls."""
import argparse
import json
import math
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

import numpy as np

from app.core.clock import aware
from app.core.config import ROOT
from eval.common import read_jsonl
from eval.memory_gate import accepted_items


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", choices=("auto", "v3", "v4"), default="auto")
    parser.add_argument("--as-of", help="Reproduce a past progress estimate from saved observation/call times")
    args = parser.parse_args()
    cutoff = aware(args.as_of) if args.as_of else None
    items = accepted_items()
    author_format = args.version == "v4" or (args.version == "auto" and (ROOT / "data/memory_development_v4/study.json").exists())
    directory = ROOT / ("results/a4_memory_v4" if author_format else "results/a4_memory_v3")
    observed = {m: read_jsonl(directory / f"dev_{m}_full_history.jsonl")
                if (directory / f"dev_{m}_full_history.jsonl").exists() else [] for m in ("qwen", "alif")}
    if cutoff:
        observed = {model: [row for row in rows if aware(row["completed_at"]) <= cutoff] for model, rows in observed.items()}
    calls = []
    if author_format:
        reused = json.loads((ROOT / "results/a4_memory_v3/model_calls.json").read_text(encoding="utf-8"))
        calls = [(row["model"], row["latency_ms"], row["created_at"]) for row in reused if row["model"] == "anchor-qwen"]
    database = ROOT / ("runtime/a4-memory-v4.db" if author_format else "runtime/a4-memory-v3.db")
    if database.exists():
        with closing(sqlite3.connect(database.as_uri()+"?mode=ro", uri=True)) as db:
            calls += list(db.execute("SELECT model,latency_ms,created_at FROM model_calls WHERE purpose='probe' ORDER BY id"))
    else:
        saved = directory / ("new_model_calls.json" if author_format else "model_calls.json")
        if saved.exists():
            calls += [(row["model"], row["latency_ms"], row["created_at"])
                      for row in json.loads(saved.read_text(encoding="utf-8"))]
    if cutoff:
        calls = [row for row in calls if aware(row[2]) <= cutoff]
    samples = {"cold": [], "cached": []}
    cold_remaining = warm_remaining = 0
    for model, rows in observed.items():
        durations = [duration/1000 for name, duration, _ in calls if name == "anchor-"+model]
        seen = set()
        for row, duration in zip(rows, durations, strict=True):
            samples["cached" if row["item_id"] in seen else "cold"].append(duration)
            seen.add(row["item_id"])
        done = {(row["item_id"], row["probe_id"]) for row in rows}
        for item in items:
            missing = sum((item["id"], probe["id"]) not in done for probe in item["probes"])
            cold = int(bool(missing) and item["id"] not in seen)
            cold_remaining += cold
            warm_remaining += missing-cold
    if not all(samples.values()):
        raise ValueError("Need measured cold and cached requests for an estimate")
    quantiles = {kind: {"n": len(values), "median_seconds": float(np.quantile(values, .5)),
                        "p95_seconds": float(np.quantile(values, .95))} for kind, values in samples.items()}
    low = (cold_remaining*quantiles["cold"]["median_seconds"]+warm_remaining*quantiles["cached"]["median_seconds"])/3600
    high = (cold_remaining*quantiles["cold"]["p95_seconds"]+warm_remaining*quantiles["cached"]["p95_seconds"])/3600
    result = {"checked_at": datetime.now(timezone.utc).isoformat(), "remaining_cold_requests": cold_remaining,
              "version": "v4" if author_format else "v3", "estimate_as_of": cutoff.isoformat() if cutoff else None,
              "remaining_cached_requests": warm_remaining, "measured_latency": quantiles,
              "remaining_compute_hours_using_medians": low, "remaining_compute_hours_using_p95": high,
              "rounded_hours_range": [math.floor(low), math.ceil(high)],
              "limitations": ["Heuristic, not a confidence interval or deadline",
                  "Unmeasured candidate speed is approximated by observed local speed",
                  "An in-flight request is conservatively counted in full",
                  "Excludes held-out memory study, new data checks and final artifact work"]}
    (directory / "runtime_estimate.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
