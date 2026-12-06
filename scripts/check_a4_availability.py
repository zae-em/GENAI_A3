"""Read-only HTTP reachability snapshot; no inference or external action is executed."""
import hashlib
import json
import time
from datetime import datetime, timezone

import httpx

from app.core.config import ROOT


def main():
    public = json.loads((ROOT / "results/a4/public_demo.json").read_text(encoding="utf-8"))
    endpoints = {"local_api": "http://127.0.0.1:8001/health", "local_web": "http://127.0.0.1:8502/_stcore/health"}
    if public.get("url"):
        endpoints["public_web"] = public["url"].rstrip("/")+"/_stcore/health"
    rows = []
    with httpx.Client(follow_redirects=True, timeout=20) as client:
        for name, url in endpoints.items():
            start = time.perf_counter()
            row = {"surface": name, "url": url, "http_status": None, "error": None}
            try:
                response = client.get(url)
                row.update(http_status=response.status_code, response_sha256=hashlib.sha256(response.content).hexdigest())
            except httpx.HTTPError as exc:
                row["error"] = type(exc).__name__
            row["elapsed_ms"] = (time.perf_counter()-start)*1000
            rows.append(row)
    passed = "public_web" in endpoints and all(row["http_status"] == 200 for row in rows)
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "http_reachable": passed, "checks": rows,
              "model_requests": 0, "external_message_sends": 0, "product_workflow_retested": False,
              "limitation": "A passive health snapshot, not a renewed functional workflow test or an evaluation-period uptime guarantee"}
    (ROOT / "results/a4/availability_check.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
