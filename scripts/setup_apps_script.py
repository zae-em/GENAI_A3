"""Prepare private bridge settings or verify a signed read-only handshake."""
import argparse
import json
import os
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import ROOT, Settings
from app.integrations.apps_script import AppsScriptWorkspace, validate_endpoint
from app.integrations.google_workspace import GoogleUnavailable, write_private_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "verify"))
    parser.add_argument("--approved", action="store_true", help="The account owner approved this setup action")
    args = parser.parse_args()
    if not args.approved:
        parser.error("Obtain owner approval for the bridge credential and deployment first")
    settings = Settings()
    path = Path(settings.google_bridge_path).resolve()
    if not path.is_relative_to((ROOT / "private").resolve()) or settings.shared_demo:
        parser.error("Run from the local profile with a path under the ignored private folder")
    if args.operation == "prepare":
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            parser.error("Private bridge settings already exist; re-use them or rotate the key explicitly")
        with os.fdopen(handle, "w", encoding="utf-8") as output:
            json.dump({"user_id": settings.google_user_id, "key": secrets.token_hex(32), "url": ""}, output, indent=2)
        print("Private settings created. Copy the key directly from the file into the new script's properties.")
        return

    settings.google_transport = "apps_script"
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
        url = validate_endpoint(config.get("url"))
        provider = AppsScriptWorkspace(settings)
        provider.check_connection()
    except (OSError, ValueError, AttributeError, GoogleUnavailable) as exc:
        sys.exit(f"Connection was not verified: {exc}")
    config.update(url=url, verified_at=datetime.now(timezone.utc).isoformat())
    write_private_json(path, config)
    print("Signed permission check passed. The check sent no email and created no event.")


if __name__ == "__main__":
    main()
