"""Owner-run Google desktop OAuth: loopback callback, PKCE/state, no password handling."""
import argparse
import base64
import hashlib
import json
import secrets
import time
import webbrowser
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import httpx
from dotenv import set_key

from app.core.config import ROOT, Settings
from app.integrations.google_workspace import SCOPES, write_private_json


class Callback(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Authorization codes must never enter access logs.

    def do_GET(self):
        incoming = urlparse(self.path)
        query = parse_qs(incoming.query)
        state = query.get("state", [""])[0]
        if incoming.path != "/callback" or not secrets.compare_digest(state, self.server.expected_state):
            self.send_error(400, "This callback does not match the current local connection request")
            return
        self.server.oauth_result = {"code": query.get("code", [None])[0], "error": query.get("error", [None])[0]}
        content = b"<!doctype html><title>Anchor Google connection</title><p>Return to the Anchor setup terminal. You may close this tab.</p>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approved", action="store_true", required=True,
                        help="Owner approved local OAuth credentials/token creation")
    parser.add_argument("--enable-local-external-actions", action="store_true")
    args = parser.parse_args()
    if not args.approved:
        raise SystemExit("Explicit owner approval required")
    settings = Settings()
    config_path = Path(settings.google_client_path)
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))["installed"]
        client_id = config["client_id"]
    except (OSError, KeyError, ValueError):
        raise SystemExit("Save your Google Desktop app OAuth client JSON at private/google/client.json. See docs/GOOGLE_SETUP.md") from None
    verifier, state = secrets.token_urlsafe(64), secrets.token_urlsafe(32)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    with HTTPServer(("127.0.0.1", 0), Callback) as server:
        server.expected_state = state
        server.oauth_result = None
        server.timeout = 1
        redirect = f"http://127.0.0.1:{server.server_port}/callback"
        url = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
            "client_id": client_id, "redirect_uri": redirect, "response_type": "code", "scope": " ".join(SCOPES),
            "code_challenge": challenge, "code_challenge_method": "S256", "state": state,
            "access_type": "offline", "prompt": "consent"})
        print("Opening Google's sign-in/permission screen. Sign in yourself; do not share your password or token.")
        if not webbrowser.open(url):
            raise SystemExit("The browser could not be opened. Retry from an interactive local terminal")
        deadline = time.monotonic() + 600
        while server.oauth_result is None and time.monotonic() < deadline:
            server.handle_request()
        result = server.oauth_result
    if not result or result.get("error") or not result.get("code"):
        raise SystemExit("Connection was cancelled or timed out. No account permission is assumed")
    try:
        response = httpx.post("https://oauth2.googleapis.com/token", data={
            "client_id": client_id, "client_secret": config.get("client_secret", ""),
            "code": result["code"], "code_verifier": verifier, "grant_type": "authorization_code", "redirect_uri": redirect}, timeout=40)
        response.raise_for_status()
        token = response.json()
        granted = set(token.get("scope", "").split())
        if not set(SCOPES).issubset(granted):
            raise ValueError("Required permissions were not granted")
        token["expires_at"] = (datetime.now(timezone.utc) + timedelta(seconds=int(token["expires_in"]))).isoformat()
        if not token.get("refresh_token"):
            raise ValueError("Offline refresh permission was not returned")
    except (httpx.HTTPError, ValueError, KeyError):
        raise SystemExit("Google did not complete the required account connection. No secrets are printed") from None
    write_private_json(settings.google_token_path, token)
    if args.enable_local_external_actions:
        set_key(str(ROOT / ".env"), "ANCHOR_EXTERNAL_ACTIONS_ENABLED", "true")
    print("Google connection saved privately. Restart the local backend. No email or Calendar event was sent.")


if __name__ == "__main__":
    main()
