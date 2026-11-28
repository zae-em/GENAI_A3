"""Install and test in a supplied fresh virtual environment on this same laptop."""
import argparse
import json
import os
import secrets
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--python", default=str(ROOT / ".verify-venv/Scripts/python.exe"))
    args = parser.parse_args()
    steps = []
    target = ROOT / "runtime" / ("reproduction-"+secrets.token_hex(5))
    target.mkdir(parents=True)
    env = os.environ.copy()
    env["ANCHOR_DATABASE_URL"] = "sqlite:///" + (target / "clean.db").as_posix()
    for command in [["-m", "pip", "install", "-r", "requirements.lock"],
                    ["-m", "pip", "install", "-e", ".", "--no-deps"],
                    ["-m", "pip", "check"], ["scripts/init_db.py"], ["-m", "pytest", "-q"]]:
        result = subprocess.run([args.python, *command], cwd=ROOT, env=env, capture_output=True, text=True)
        steps.append({"command": ["python", *command], "exit_code": result.returncode,
                      "stdout_tail": result.stdout[-4000:], "stderr_tail": result.stderr[-2000:]})
        print(f"{command}: exit {result.returncode}", flush=True)
        if result.returncode:
            break
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "fresh_virtual_environment": True,
              "independent_clean_machine": False, "model_assets_reused": True,
              "steps": steps, "all_checks_passed": len(steps) == 5 and all(s["exit_code"] == 0 for s in steps),
              "limitation": "Same Windows laptop, shared installed Python and cached wheels; no independent-machine or Docker claim"}
    (ROOT / "results/reproduction_check.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    raise SystemExit(0 if report["all_checks_passed"] else 1)


if __name__ == "__main__":
    main()
