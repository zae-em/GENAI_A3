"""Verify the separately versioned dataset containing all three members' real reviews."""
import hashlib
import json
import subprocess

from app.core.config import ROOT
from eval.common import sha
from eval.run_reviewed import verify_freeze

DATA = ROOT / "data/available_eval_v2"
OUT = ROOT / "results/a4_expanded"


def verify_expanded():
    original = verify_freeze()
    path = DATA / "freeze.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    for name, digest in {path.relative_to(ROOT).as_posix(): sha(path), **manifest["files"]}.items():
        blob = subprocess.check_output(["git", "show", "HEAD:"+name], cwd=ROOT)
        if sha(ROOT / name) != digest or hashlib.sha256(blob).hexdigest() != digest:
            raise ValueError("Expanded data and inference source must be committed unchanged: "+name)
    for setting in ("model", "context_window", "max_output_tokens", "temperature", "generation_seed",
                    "extraction_alternatives", "agent_alternatives", "agent_mode", "guard_enabled_in_both_conditions"):
        if manifest["config"][setting] != original["config"][setting]:
            raise ValueError("Expanded comparison changed a recorded inference setting")
    return manifest
