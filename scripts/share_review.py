"""Open three protected review forms after explicit download/key/sharing approval."""
import argparse
import hashlib
import json
import re
import secrets
import subprocess
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import httpx

from app.review.workflow import save_private_member_links

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--approve-download", action="store_true")
    parser.add_argument("--approve-access-key", action="store_true")
    parser.add_argument("--approve-share", action="store_true")
    args = parser.parse_args()
    if not all([args.approve_download, args.approve_access_key, args.approve_share]):
        parser.error("Approval required for the official connector, private access key and internet sharing")
    if (ROOT / "private/review_links.json").exists():
        raise SystemExit("Existing private form links are in private/Review_Links.txt; this command will not rotate active links")
    assert httpx.get("http://127.0.0.1:8502/_stcore/health", timeout=5).status_code == 200
    directory = (ROOT / "runtime/cloudflared").resolve()
    assert directory.is_relative_to(ROOT.resolve())
    directory.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request("https://api.github.com/repos/cloudflare/cloudflared/releases/latest",
                                     headers={"User-Agent": "Anchor-assignment-review"})
    with urllib.request.urlopen(request, timeout=30) as response:
        release = json.load(response)
    asset = next(x for x in release["assets"] if x["name"] == "cloudflared-windows-amd64.exe")
    digest = asset.get("digest") or ""
    if not digest.startswith("sha256:"):
        raise SystemExit("No official SHA-256 was published; connector download refused")
    expected = digest.split(":", 1)[1]
    binary = directory / asset["name"]
    if not binary.exists() or hashlib.sha256(binary.read_bytes()).hexdigest() != expected:
        temporary = binary.with_suffix(".partial")
        # Bounded byte ranges avoid an indefinitely stalled large response on this connection.
        start_at = temporary.stat().st_size if temporary.exists() else 0
        if start_at > asset["size"] or start_at % (1024*1024):
            temporary.write_bytes(b"")
            start_at = 0

        def fetch(start):
            end = min(asset["size"]-1, start+1024*1024-1)
            chunk = directory / f"chunk-{start}.bin"
            if chunk.exists() and chunk.stat().st_size == end-start+1:
                return chunk
            subprocess.run(["curl.exe", "--fail", "--silent", "--show-error", "--location",
                            "--connect-timeout", "10", "--max-time", "35", "--retry", "3",
                            "--range", f"{start}-{end}", "--output", str(chunk), asset["browser_download_url"]],
                           check=True, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if chunk.stat().st_size != end-start+1:
                raise SystemExit("Connector range response had an unexpected size; download refused")
            return chunk

        starts = list(range(start_at, asset["size"], 1024*1024))
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures = {pool.submit(fetch, start): start for start in starts}
            done = 0
            for future in as_completed(futures):
                future.result()
                done += 1
                if done % 8 == 0 or done == len(starts):
                    print("Connector chunks received:", done, "/", len(starts), flush=True)
        with temporary.open("ab") as target:
            for start in starts:
                target.write((directory / f"chunk-{start}.bin").read_bytes())
        if temporary.stat().st_size != asset["size"] or hashlib.sha256(temporary.read_bytes()).hexdigest() != expected:
            raise SystemExit("Official connector size/hash check failed; it was not executed")
        temporary.replace(binary)
    private = ROOT / "private"
    private.mkdir(exist_ok=True)
    key = secrets.token_urlsafe(32)
    access = {"key_sha256": hashlib.sha256(key.encode()).hexdigest(), "created_at": datetime.now(timezone.utc).isoformat()}
    (private / "live_review_access.json").write_text(json.dumps(access), encoding="utf-8")
    log_path = directory / "tunnel.log"
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen([str(binary), "tunnel", "--no-autoupdate", "--protocol", "http2",
                                    "--url", "http://127.0.0.1:8502"], cwd=directory, stdout=log, stderr=log,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    hostname = None
    for _ in range(150):
        match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", log_path.read_text(encoding="utf-8", errors="replace"))
        if match:
            hostname = match[0]
            break
        if process.poll() is not None:
            raise SystemExit("Connector stopped; inspect runtime/cloudflared/tunnel.log")
        time.sleep(.4)
    if hostname is None:
        process.terminate()
        raise SystemExit("No temporary hostname assigned; sharing was not established")
    links = {mode: hostname+"/?"+urllib.parse.urlencode({"review": mode, "key": key}) for mode in ["student", "language", "blind"]}
    record = {"hostname": hostname, "links": links, "access_key": key, "pid": process.pid,
              "started": datetime.now(timezone.utc).isoformat(), "binary": str(binary)}
    save_private_member_links(ROOT, record)
    (private / "Review_Links.txt").write_text("Anchor private review forms - share with your reviewers only\n\n"+
        "\n\n".join(f"{mode}:\n{url}" for mode, url in links.items())+
        "\n\nKeep this laptop awake and connected. Links stop when the tunnel closes.\n", encoding="utf-8")
    healthy = False
    for _ in range(20):
        try:
            if httpx.get(hostname+"/_stcore/health", timeout=10).status_code == 200:
                healthy = True
                break
        except httpx.HTTPError:
            pass
        time.sleep(.5)
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "connector_release": release["tag_name"],
              "connector_sha256": expected, "official_hash_verified": True, "external_health_responds": healthy,
              "access_key_required": True, "accounts_created": False, "paid_service_enabled": False,
              "private_links_excluded_from_submission": True}
    (ROOT / "results/review_sharing.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    print("Three private form links saved to private/Review_Links.txt. External health:", healthy)


if __name__ == "__main__":
    main()
