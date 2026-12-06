"""Read-only checks after starting the explicitly isolated Compose smoke stack."""
import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone

import httpx

from app.core.config import ROOT, Settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-image", help="Record and verify an existing local dependency cache used for this build")
    options = parser.parse_args()
    base = None
    if options.base_image:
        identity = subprocess.check_output(["docker", "image", "inspect", options.base_image,
                                           "--format", "{{.Id}}"], text=True).strip()
        captured = subprocess.check_output(["docker", "run", "--rm", "--pull", "never", "--network", "none",
            "--entrypoint", "python", options.base_image, "-c",
            "import hashlib,pathlib;print(hashlib.sha256(pathlib.Path('/app/requirements.lock').read_bytes()).hexdigest())"],
            text=True).strip()
        current = hashlib.sha256((ROOT / "requirements.lock").read_bytes()).hexdigest()
        if captured != current:
            raise SystemExit("The existing dependency image has a different requirements lock")
        base = {"image": options.base_image, "image_id": identity, "requirements_lock_sha256": current,
                "lock_matches_checkout": True, "default_ci_base": "python:3.12-slim"}
    args = ["docker", "compose", "-p", "anchor-a4-smoke", "-f", "docker-compose.yml", "-f", "docker-compose.smoke.yml"]
    process = subprocess.run([*args, "ps", "--all", "--format", "json"], cwd=ROOT, capture_output=True, text=True)
    if process.returncode:
        report = {"checked_at": datetime.now(timezone.utc).isoformat(), "status": "unavailable",
                  "error": process.stderr.strip(), "containers_started_by_this_script": False}
    else:
        text = process.stdout.strip()
        services = json.loads(text) if text.startswith("[") else [json.loads(line) for line in text.splitlines() if line.strip()]
        by_name = {row["Service"]: row for row in services}
        cfg = Settings()
        with httpx.Client(timeout=30, headers={"X-API-Key": cfg.api_key, "X-User-ID": "demo"}) as client:
            health = client.get("http://127.0.0.1:8000/health")
            tasks = client.get("http://127.0.0.1:8000/tasks")
            web = client.get("http://127.0.0.1:8501")
        checks = {"migration_completed": by_name.get("migrate", {}).get("ExitCode") == 0,
                  "backend_running": by_name.get("backend", {}).get("State") == "running",
                  "web_running": by_name.get("web", {}).get("State") == "running",
                  "scheduler_running": by_name.get("scheduler", {}).get("State") == "running",
                  "backend_healthy": health.status_code == 200,
                  "isolated_tasks_empty": tasks.status_code == 200 and tasks.json() == [],
                  "frontend_reachable": web.status_code == 200}
        probe = subprocess.run([*args, "exec", "-T", "backend", "python", "-c",
                                "import json,httpx; from pathlib import Path; from app.core.config import Settings; "
                                "from tokenizers import Tokenizer; s=Settings(); "
                                "r=httpx.get(s.model_url+'/api/tags',timeout=15); r.raise_for_status(); "
                                "t=Tokenizer.from_file(str(Path(s.tokenizer_path)/'tokenizer.json')); "
                                "print(json.dumps({'host_model_visible':any(x.get('name','').split(':')[0]==s.model.split(':')[0] "
                                "for x in r.json()['models']), 'tokenizer_loaded':len(t.encode('Fictional check').ids)>0}))"],
                               cwd=ROOT, capture_output=True, text=True)
        prerequisite = json.loads(probe.stdout) if probe.returncode == 0 else {"probe_error": probe.stderr.strip()}
        checks["host_model_and_tokenizer_available"] = all(prerequisite.get(key) for key in ("host_model_visible", "tokenizer_loaded"))
        report = {"checked_at": datetime.now(timezone.utc).isoformat(), "status": "passed" if all(checks.values()) else "failed",
                  "checks": checks, "services": services, "health": health.json(),
                  "scope": "Application containers with separate smoke DBs; existing host Ollama remains an explicit prerequisite",
                  "inference_prerequisite": prerequisite,
                  "verified_local_build_base": base,
                  "model_or_dataset_downloaded": False, "external_messages_sent": False}
    (ROOT / "results/a4/compose_verification.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "services"}, indent=2))


if __name__ == "__main__":
    main()
