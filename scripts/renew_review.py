"""Renew a lost temporary tunnel while retaining the existing private key and human records."""
import hashlib
import json
import re
import subprocess
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def stop_owned_connector(record):
    pid = int(record["pid"])
    query = (f"Get-CimInstance Win32_Process -Filter 'ProcessId={pid}' | "
             "Select-Object ExecutablePath,CommandLine,@{n='Started';e={$_.CreationDate.ToUniversalTime().ToString('o')}} | ConvertTo-Json")
    options = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0), "capture_output": True, "text": True}
    found = subprocess.run(["powershell", "-NoProfile", "-Command", query], check=True, **options).stdout.strip()
    if not found:
        return
    process = json.loads(found)
    same_image = Path(process["ExecutablePath"]).resolve() == Path(record["binary"]).resolve()
    same_origin = "http://127.0.0.1:8502" in process["CommandLine"]
    difference = abs((datetime.fromisoformat(process["Started"]) - datetime.fromisoformat(record["started"])).total_seconds())
    if not same_image or not same_origin or difference > 120:
        raise SystemExit("Recorded connector identity changed; refused to stop an unrelated process")
    subprocess.run(["powershell", "-NoProfile", "-Command", f"Stop-Process -Id {pid}"], check=True, **options)


def main():
    private = ROOT / "private"
    record_path = private / "review_links.json"
    old = json.loads(record_path.read_text(encoding="utf-8"))
    try:
        if httpx.get(old["hostname"]+"/_stcore/health", timeout=8).status_code == 200:
            print("The existing form connection is healthy; private links were left unchanged.")
            return
    except httpx.HTTPError:
        pass
    binary = Path(old["binary"]).resolve()
    if not binary.is_relative_to((ROOT / "runtime/cloudflared").resolve()):
        raise SystemExit("Connector path is outside the approved workspace directory")
    previous_check = json.loads((ROOT / "results/review_sharing.json").read_text())
    if hashlib.sha256(binary.read_bytes()).hexdigest() != previous_check["connector_sha256"]:
        raise SystemExit("Approved connector checksum changed; renewal refused")
    access = json.loads((private / "live_review_access.json").read_text())
    key = old["access_key"]
    if hashlib.sha256(key.encode()).hexdigest() != access["key_sha256"]:
        raise SystemExit("Private access configuration changed; renewal refused")
    assert httpx.get("http://127.0.0.1:8502/_stcore/health", timeout=5).status_code == 200
    stop_owned_connector(old)
    started = datetime.now(timezone.utc)
    log_path = binary.parent / ("renewal-"+started.strftime("%Y%m%d-%H%M%S")+".log")
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen([str(binary), "tunnel", "--no-autoupdate", "--protocol", "http2",
                                    "--url", "http://127.0.0.1:8502"], cwd=binary.parent, stdout=log, stderr=log,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    hostname = None
    for _ in range(180):
        text = log_path.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", text)
        if match:
            hostname = match[0]
            break
        if process.poll() is not None:
            raise SystemExit("Connector stopped; inspect the renewal log")
        time.sleep(.5)
    if not hostname:
        process.terminate()
        raise SystemExit("No new hostname was assigned")
    links = {mode: hostname+"/?"+urllib.parse.urlencode({"review": mode, "key": key}) for mode in ["student", "language", "blind"]}
    updated = old | {"hostname": hostname, "links": links, "pid": process.pid,
                     "started": started.isoformat(), "log": str(log_path)}
    (private / "previous_review_links.json").write_text(json.dumps(old, indent=2), encoding="utf-8")
    temporary = record_path.with_suffix(".tmp")
    temporary.write_text(json.dumps(updated, indent=2), encoding="utf-8")
    temporary.replace(record_path)
    (private / "Review_Links.txt").write_text("Anchor private review forms - replacement links\n\n"+
        "\n\n".join(f"{mode}:\n{url}" for mode, url in links.items())+
        "\n\nKeep the laptop awake and connected. Temporary tunnel links can be invalidated.\n", encoding="utf-8")
    healthy = False
    for _ in range(30):
        try:
            if httpx.get(hostname+"/_stcore/health", timeout=8).status_code == 200:
                healthy = True
                break
        except httpx.HTTPError:
            pass
        time.sleep(2)
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "reason": "Previous tunnel no longer recognized; old hostname stopped resolving",
              "existing_access_key_retained": True, "review_data_modified": False, "new_account_or_token_created": False,
              "connector_hash_verified": True, "external_health_responds": healthy}
    (ROOT / "results/review_renewal.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    print("Replacement private form links saved. Public health:", healthy)


if __name__ == "__main__":
    main()
