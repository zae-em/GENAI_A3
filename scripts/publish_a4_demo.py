"""Open the owner-approved temporary tunnel to the protected fictional demo."""
import json
import os
import re
import subprocess
import time
from datetime import datetime, timezone

import httpx

from app.core.config import ROOT


def main():
    authorization = json.loads((ROOT / "docs/authorizations.json").read_text(encoding="utf-8"))
    if not authorization.get("public_product_publication_approved"):
        raise SystemExit("Owner's public-product approval is required")
    services = json.loads((ROOT / "runtime/a4-demo-services.json").read_text(encoding="utf-8"))
    if not services or not all(row.get("public_profile") for row in services):
        raise SystemExit("Refuse publication until the private-code public profile is running")
    binary = ROOT / "runtime/cloudflared.exe"
    preparation = json.loads((ROOT / "results/a4/public_demo_preparation.json").read_text(encoding="utf-8"))
    log = ROOT / "runtime/cloudflared-public.log"
    with log.open("w", encoding="utf-8") as handle:
        child = subprocess.Popen([str(binary), "tunnel", "--no-autoupdate", "--url", "http://127.0.0.1:8502"],
                                 cwd=ROOT, stdout=handle, stderr=handle,
                                 creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    (ROOT / "runtime/cloudflared-public-process.json").write_text(json.dumps({"pid": child.pid, "executable": str(binary),
        "started_at": datetime.now(timezone.utc).isoformat()}, indent=2)+"\n", encoding="utf-8")
    deadline = time.monotonic()+55
    url = None
    while time.monotonic() < deadline:
        if child.poll() is not None:
            raise SystemExit("Connector exited; inspect runtime/cloudflared-public.log")
        body = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
        urls = re.findall(r"https://[a-z0-9-]+\.trycloudflare\.com", body)
        if urls:
            url = urls[-1]
            break
        time.sleep(0.5)
    if not url:
        raise SystemExit("Connector has not returned a hostname; do not create a guessed public link")
    status, error = None, None
    try:
        response = httpx.get(url, timeout=30, follow_redirects=True)
        status = response.status_code
    except httpx.HTTPError as exc:
        error = type(exc).__name__
    report = {"url": url, "local_url": "http://127.0.0.1:8502", "provider": "Cloudflare Quick Tunnel",
              "created_at": datetime.now(timezone.utc).isoformat(), "connector_release": preparation["release"],
              "temporary": True, "requires_host_awake": True, "hostname_changes_on_restart": True,
              "private_code_required": True, "admin_controls_hidden": True,
              "http_status": status, "connection_error": error, "browser_authentication_verified": False,
              "paid_resources": False, "new_account_created": False, "owner_approved": True,
              "source": "https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/"}
    (ROOT / "results/a4/public_demo.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
