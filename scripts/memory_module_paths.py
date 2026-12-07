"""Locate the separately registered active development revision for reporting."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def active_memory_module():
    bounded = (ROOT / "data/memory_module_v2/study.json").exists()
    return {"study": "data/memory_module_v2/study.json" if bounded else "data/memory_module_v1/study.json",
            "out": "results/a4_modules/memory_bounded" if bounded else "results/a4_modules/memory",
            "journal": "runtime/a4-memory-module-bounded.db" if bounded else "runtime/a4-memory-module.db",
            "calls": "runtime/a4-memory-module-bounded-calls.db" if bounded else "runtime/a4-memory-module-calls.db"}
