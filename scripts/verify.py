"""Re-run engineering checks and generate their evidence; this is not an AI benchmark."""
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main():
    (ROOT / "runtime").mkdir(exist_ok=True)
    checks = []
    for args in [["-m", "ruff", "check", "app", "eval", "scripts", "tests", "web", "migrations"],
                 ["-m", "pytest", "-q", "--junitxml=runtime/unit-tests.xml"]]:
        result = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True, check=False)
        print(result.stdout)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
        checks.append({"command": ["python", *args], "exit_code": result.returncode,
                       "stdout": result.stdout, "stderr": result.stderr})
    tests = ET.parse(ROOT / "runtime" / "unit-tests.xml").getroot().findall(".//testcase")
    failed = sum(x.find("failure") is not None or x.find("error") is not None for x in tests)
    skipped = sum(x.find("skipped") is not None for x in tests)
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "checks": checks,
        "functional_test_cases": len(tests), "passed": len(tests)-failed-skipped, "failed": failed, "skipped": skipped,
        "all_checks_passed": all(x["exit_code"] == 0 for x in checks),
        "limitation": "Controlled test doubles validate software behavior; these are not real-model accuracy results."}
    (ROOT / "results" / "verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    raise SystemExit(0 if report["all_checks_passed"] else 1)

if __name__ == "__main__":
    main()
