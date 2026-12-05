"""Approved official connector download and private demo code preparation."""
import argparse
import hashlib
import json
import re
import secrets
import subprocess
from datetime import datetime, timezone

import httpx

from app.core.config import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approved", action="store_true", help="Owner explicitly approved this download and private access-code creation")
    args = parser.parse_args()
    if not args.approved:
        raise SystemExit("Requires explicit owner approval; nothing downloaded or created")
    version = "2026.12.0"
    with httpx.Client(timeout=90, follow_redirects=True) as client:
        release = client.get(f"https://api.github.com/repos/cloudflare/cloudflared/releases/tags/{version}")
        release.raise_for_status()
        metadata = release.json()
        asset = next(a for a in metadata["assets"] if a["name"] == "cloudflared-windows-amd64.exe")
        match = re.search(r"cloudflared-windows-amd64\.exe:\s*([a-f0-9]{64})", metadata["body"])
        expected = asset.get("digest", "").removeprefix("sha256:") or (match[1] if match else "")
        if not re.fullmatch(r"[a-f0-9]{64}", expected):
            raise SystemExit("Official asset checksum missing; refuse unverified download")
        binary = ROOT / "runtime/cloudflared.exe"
        if not binary.exists() or hashlib.sha256(binary.read_bytes()).hexdigest() != expected:
            partial = binary.with_suffix(".part")
            with client.stream("GET", asset["browser_download_url"]) as response:
                response.raise_for_status()
                with partial.open("wb") as handle:
                    for chunk in response.iter_bytes(1024*1024):
                        handle.write(chunk)
            if partial.stat().st_size != asset["size"] or hashlib.sha256(partial.read_bytes()).hexdigest() != expected:
                raise SystemExit("Connector size or checksum mismatch; executable was not installed")
            partial.replace(binary)
    private = ROOT / "private/a4_demo_access.json"
    if not private.exists():
        code = secrets.token_urlsafe(18)
        private.write_text(json.dumps({"code": code, "sha256": hashlib.sha256(code.encode()).hexdigest(),
                                      "created_at": datetime.now(timezone.utc).isoformat(),
                                      "scope": "Shared fictional Anchor demo only; not a model/API/admin key"}, indent=2)+"\n", encoding="utf-8")
    version_output = subprocess.check_output([str(binary), "--version"], text=True).strip()
    report = {"release": version, "source": asset["browser_download_url"], "bytes": binary.stat().st_size,
              "sha256": expected, "official_checksum_verified": True, "reported_version": version_output,
              "approved_by_owner": True, "private_code_in_repository": False, "paid_resources": False,
              "created_at": datetime.now(timezone.utc).isoformat()}
    (ROOT / "results/a4/public_demo_preparation.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
