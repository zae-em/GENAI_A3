"""Rescore committed evidence in a separate clone with no private assets."""
import hashlib
import json
import subprocess
import sys
import uuid
from datetime import datetime, timezone

from app.core.config import ROOT
from scripts.a4_scope import current_scope
from scripts.memory_module_paths import active_memory_module


def main():
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    branch = subprocess.check_output(["git", "branch", "--show-current"], cwd=ROOT, text=True).strip()
    target = ROOT / "runtime" / ("a4-clean-reproduction-" + uuid.uuid4().hex[:12])
    subprocess.run(["git", "clone", "--no-hardlinks", "--single-branch", "--branch", branch,
                    str(ROOT), str(target)], check=True, capture_output=True)
    private_absent = all(not (target / name).exists() for name in (".env", "private", "runtime", "models"))
    commands = [[sys.executable, "-c", "from eval.run_reviewed import verify_freeze; verify_freeze()"],
                [sys.executable, "-m", "scripts.analyze_a4"],
                [sys.executable, "-m", "eval.inspect_robustness"]]
    expanded_path = ROOT / "results/a4_expanded/analysis.json"
    expanded = (current_scope()["results"] == "results/a4_expanded" and expanded_path.exists()
                and json.loads(expanded_path.read_text(encoding="utf-8")).get("status") == "complete_limited_comparison")
    if expanded:
        commands += [[sys.executable, "-c", "from eval.expanded_evidence import verify_expanded; verify_expanded(require_runner=True)"],
                     [sys.executable, "-m", "scripts.analyze_a4", "--expanded"],
                     [sys.executable, "-m", "eval.inspect_robustness", "--expanded"]]
    retained_path = ROOT / "results/a4_retained_development/scored.json"
    retained = retained_path.exists() and json.loads(retained_path.read_text(encoding="utf-8")).get("status") == "complete_development_calibration"
    if retained:
        commands += [[sys.executable, "-c", "from eval.retained_development import verify; verify()"],
                     [sys.executable, "-m", "scripts.analyze_retained_development"]]
    module_path = ROOT / (active_memory_module()["out"]+"/scored.json")
    module_value = json.loads(module_path.read_text(encoding="utf-8")) if module_path.exists() else {}
    module = module_value.get("status") == "complete_development_calibration"
    module_partial = module_value.get("status") == "incomplete_development_calibration" and module_value.get("observations", 0) > 0
    if module or module_partial:
        commands += [[sys.executable, "-c", "from eval.memory_module_bounded import verify; verify()"],
                     [sys.executable, "-m", "scripts.analyze_memory_module", *(["--allow-partial"] if module_partial else [])]]
    checks = []
    for args in commands:
        result = subprocess.run(args, cwd=target, capture_output=True, text=True)
        checks.append({"command": ["python", *args[1:]], "exit_code": result.returncode,
                       "stdout": result.stdout, "stderr": result.stderr})
        if result.returncode:
            raise RuntimeError(result.stdout + result.stderr)
    compared = []
    paths = ["results/a4/main_results.csv", "submission/a4/paper/generated/numbers.tex",
             "submission/a4/paper/generated/main_results.tex", "submission/a4/paper/generated/result_discussion.tex",
             "submission/a4/paper/generated/robustness.tex"]
    if expanded:
        paths += ["results/a4_expanded/main_results.csv"] + ["submission/a4/paper/generated_expanded/"+name
                  for name in ("numbers.tex", "main_results.tex", "result_discussion.tex", "robustness.tex")]
    if retained:
        paths += ["results/a4_retained_development/main_results.csv",
                  "submission/a4/paper/generated_memory/retained_development.tex"]
    if module or module_partial:
        paths += [(active_memory_module()["out"]+"/main_results.csv"), "submission/a4/paper/generated_memory/module_experiment.tex"]
    for name in paths:
        # Git normalizes text on Windows; compare canonical newline bytes.
        before = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
        after = (target / name).read_bytes().replace(b"\r\n", b"\n")
        compared.append({"path": name, "matches": before == after,
                         "sha256": hashlib.sha256(after).hexdigest()})
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "source_commit": head,
              "method": "Separate Git clone, existing checked Python environment; no install or model request",
              "private_assets_absent_before_run": private_absent,
              "commands": checks, "compared": compared,
              "expanded_three_reviewer_analysis_checked": expanded,
              "accepted_development_compaction_checked": retained,
              "bilingual_memory_module_checked": module,
              "bilingual_memory_module_partial_checked": module_partial,
              "passed": private_absent and all(row["matches"] for row in compared),
              "model_or_dataset_downloads": False, "external_messages_sent": False,
              "limitation": "Confirms source/output portability in a clean clone on this laptop, not a second physical machine"}
    (ROOT / "results/a4/reproduction_check.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "commands"}, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
