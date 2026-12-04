"""Create private review keys only after explicit cloud-publishing approval.

Publishing/source-repository credentials are never handled or stored by this script.
"""
import argparse
import hashlib
import json
import secrets
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from app.review.team import SHORT_NAMES

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--approved", action="store_true")
    args = parser.parse_args()
    if not args.approved:
        parser.error("User approval is required before creating private-link keys")
    origin = urlsplit(args.url)
    if origin.scheme != "https" or not origin.hostname or origin.query or origin.fragment or origin.username or origin.password:
        parser.error("Use the exact returned hosted HTTPS origin")
    private = ROOT / "private"
    private.mkdir(exist_ok=True)
    path = private / "cloud_review_access.json"
    if path.exists():
        config = json.loads(path.read_text(encoding="utf-8"))
        if config["project_id"] != args.project_id:
            raise SystemExit("Existing cloud review site differs; keys were not replaced")
        config["url"] = args.url.rstrip("/")
    else:
        config = {"project_id": args.project_id, "url": args.url.rstrip("/"),
                  "member_keys": {member: secrets.token_urlsafe(32) for member in SHORT_NAMES},
                  "export_key": secrets.token_urlsafe(32), "created_at": datetime.now(timezone.utc).isoformat()}
    path.write_text(json.dumps(config, indent=2)+"\n", encoding="utf-8", newline="\n")
    links = {member: config["url"]+"/?"+urlencode({"p": short.lower(), "k": config["member_keys"][member]})
             for member, short in SHORT_NAMES.items()}
    (private / "Cloud_Review_Links.txt").write_text("Anchor cloud review links - share each person's own link only\n\n"+
        "\n\n".join(f"{SHORT_NAMES[member]}\n{url}" for member, url in links.items())+
        "\n\nThese links use cloud storage and do not depend on the laptop staying on. Keep the access keys private.\n", encoding="utf-8")
    # Only irreversible digests leave this script's output, never the private keys.
    print(json.dumps({"project_id": args.project_id,
                      "review_token_hashes": {member: hashlib.sha256(value.encode()).hexdigest() for member, value in config["member_keys"].items()},
                      "review_export_hash": hashlib.sha256(config["export_key"].encode()).hexdigest(),
                      "private_links_saved": True}))


if __name__ == "__main__":
    main()
