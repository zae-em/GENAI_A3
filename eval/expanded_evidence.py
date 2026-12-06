"""Verify the separately versioned dataset containing all three members' real reviews."""
import hashlib
import json
import subprocess

from app.core.config import ROOT
from eval.common import sha
from eval.run_reviewed import verify_freeze

DATA = ROOT / "data/available_eval_v2"
OUT = ROOT / "results/a4_expanded"


def verify_expanded(require_runner=False):
    original = verify_freeze()
    path = DATA / "freeze.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    protected = {path.relative_to(ROOT).as_posix(): sha(path), **manifest["files"]}
    if require_runner:
        seal = DATA / "runner_freeze.json"
        runner = json.loads(seal.read_text(encoding="utf-8"))
        if runner["dataset_freeze_sha256"] != sha(path):
            raise ValueError("Runner seal belongs to another dataset")
        protected.update({seal.relative_to(ROOT).as_posix(): sha(seal), **runner["files"]})
    for name, digest in protected.items():
        blob = subprocess.check_output(["git", "show", "HEAD:"+name], cwd=ROOT)
        if sha(ROOT / name) != digest or hashlib.sha256(blob).hexdigest() != digest:
            raise ValueError("Expanded data and inference source must be committed unchanged: "+name)
    for setting in ("model", "context_window", "max_output_tokens", "temperature", "generation_seed",
                    "extraction_alternatives", "agent_alternatives", "agent_mode", "guard_enabled_in_both_conditions"):
        if manifest["config"][setting] != original["config"][setting]:
            raise ValueError("Expanded comparison changed a recorded inference setting")
    return manifest
