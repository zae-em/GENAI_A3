"""Run focused review-collection checks; never score models or create human responses."""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

from scripts.sync_cloud_reviews import ROOT


def main():
    checks = [
        ("Python review checks", [sys.executable, "-m", "pytest", "tests/test_next_review_batch.py", "tests/test_cloud_review_import.py", "tests/test_team_mobile.py", "tests/test_review_records.py", "-q"], ROOT),
        ("Python lint", [sys.executable, "-m", "ruff", "check", "scripts/audit_team_batch.py", "scripts/audit_a4_review_queue.py", "scripts/prepare_a4_next_batch.py", "scripts/export_cloud_review_batch.py", "scripts/sync_cloud_reviews.py", "scripts/verify_a4_review_phase.py", "app/review/records.py", "tests/test_next_review_batch.py", "tests/test_cloud_review_import.py"], ROOT),
        ("Cloud service checks", ["node", "--experimental-strip-types", "--test", "tests/review-service.test.ts"], ROOT / "cloud-review"),
        ("Cloud TypeScript", ["node", "node_modules/typescript/bin/tsc", "--noEmit"], ROOT / "cloud-review"),
        ("Queue data and versions", [sys.executable, "-m", "scripts.audit_a4_review_queue"], ROOT),
    ]
    results = []
    for name, command, cwd in checks:
        run = subprocess.run(command, cwd=cwd, env=os.environ | {"PYTHONUTF8": "1"}, capture_output=True, text=True, encoding="utf-8", errors="replace")
        results.append({"name": name, "command": command, "exit_code": run.returncode, "stdout": run.stdout, "stderr": run.stderr})
        print(name + ": " + ("PASS" if run.returncode == 0 else "FAIL"))
    report = {"generated_at": datetime.now(timezone.utc).isoformat(), "checks": results,
              "all_focused_checks_passed": all(row["exit_code"] == 0 for row in results),
              "browser_qa": {"mode": "Recorded observations from this session's read-only local browser QA; this command does not rerun browser actions", "memory_questions_visible": True,
                             "english_roman_urdu_and_urdu_script_checked": True, "phone_overflow_observed": False,
                             "typing_fields_or_checkbox_inputs": False, "actual_review_submissions_by_agent": False},
              "full_python_suite": "Not rerun; previous Windows Application Control SciPy import failure remains recorded in results/verification.json",
              "final_model_evaluations_run": False}
    (ROOT / "results/a4_review_phase_verification.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    raise SystemExit(not report["all_focused_checks_passed"])


if __name__ == "__main__":
    main()
