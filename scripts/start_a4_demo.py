"""Start an isolated local demo with existing credentials, without publishing it."""
import argparse
import json
import os
import socket
import subprocess
import sys
from datetime import datetime, timezone

from app.core.config import ROOT, Settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public-profile", action="store_true", help="Require an already approved private access code; does not publish a link")
    args = parser.parse_args()
    cfg = Settings()
    if not cfg.api_key or not cfg.admin_key:
        raise SystemExit("Existing local credentials are required; this command does not create credentials")
    for port in (8001, 8502):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                raise SystemExit(f"Port {port} is in use. Do not start duplicate demo services.")
    environment = os.environ.copy()
    environment.update(ANCHOR_DATABASE_URL=f"sqlite:///{(ROOT / 'runtime/a4-demo.db').as_posix()}",
                       ANCHOR_SCHEDULER_DATABASE_URL=f"sqlite:///{(ROOT / 'runtime/a4-demo-scheduler.db').as_posix()}",
                       ANCHOR_API_URL="http://127.0.0.1:8001", ANCHOR_ALLOWED_WEB_USERS="demo",
                       ANCHOR_WEB_USER="demo", ANCHOR_DEMO_CLOCK_ENABLED="false")
    if args.public_profile:
        access_path = ROOT / "private/a4_demo_access.json"
        if not access_path.exists():
            raise SystemExit("Public profile requires owner-approved private access configuration; none is created automatically")
        access = json.loads(access_path.read_text(encoding="utf-8"))
        environment.update(ANCHOR_SHARED_DEMO="true", ANCHOR_DEMO_ACCESS_SHA256=access["sha256"],
                           ANCHOR_EXTERNAL_ACTIONS_ENABLED="false")
    subprocess.run([sys.executable, "scripts/init_db.py"], cwd=ROOT, env=environment, check=True)
    services = {
        "backend": ["-m", "uvicorn", "app.api.main:app", "--host", "127.0.0.1", "--port", "8001", "--workers", "1"],
        "web": ["-m", "streamlit", "run", "web/streamlit_app.py", "--server.headless", "true", "--server.address", "127.0.0.1",
                "--server.port", "8502", "--browser.gatherUsageStats", "false"],
        "scheduler": ["-m", "app.scheduler.jobs"],
    }
    records = []
    for name, arguments in services.items():
        with (ROOT / f"runtime/a4-demo-{name}.out.log").open("a") as output, (ROOT / f"runtime/a4-demo-{name}.err.log").open("a") as error:
            child = subprocess.Popen([sys.executable, *arguments], cwd=ROOT, env=environment,
                                     stdout=output, stderr=error, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        records.append({"name": name, "pid": child.pid, "executable": sys.executable,
                        "public_profile": args.public_profile,
                        "started_at": datetime.now(timezone.utc).isoformat()})
    (ROOT / "runtime/a4-demo-services.json").write_text(json.dumps(records, indent=2)+"\n", encoding="utf-8")
    print("Isolated Anchor demo: http://127.0.0.1:8502 | No public link or external message created")


if __name__ == "__main__":
    main()
