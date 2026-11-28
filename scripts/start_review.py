"""Start the local human-review app in a hidden background process; never accept data."""
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def main():
    url = "http://127.0.0.1:8502"
    try:
        existing = httpx.get(url+"/_stcore/health", timeout=2)
        if existing.status_code == 200:
            print("Review service already responds at " + url)
            return
    except httpx.HTTPError:
        pass
    (ROOT / "runtime").mkdir(exist_ok=True)
    with (ROOT / "runtime/review.out.log").open("a") as out, (ROOT / "runtime/review.err.log").open("a") as err:
        process = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "web/review_app.py",
                                    "--server.headless", "true", "--server.address", "127.0.0.1",
                                    "--server.port", "8502", "--browser.gatherUsageStats", "false"],
                                   cwd=ROOT, stdout=out, stderr=err,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    (ROOT / "runtime/review_service.json").write_text(json.dumps({"pid": process.pid,
        "executable": sys.executable, "started": datetime.now(timezone.utc).isoformat()}), encoding="utf-8")
    for _ in range(30):
        try:
            if httpx.get(url+"/_stcore/health", timeout=2).status_code == 200:
                print("Review page ready: " + url)
                return
        except httpx.HTTPError:
            pass
        time.sleep(.3)
    raise SystemExit("Review service did not start; see runtime/review.err.log")


if __name__ == "__main__":
    main()
