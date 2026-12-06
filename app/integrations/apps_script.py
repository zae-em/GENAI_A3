"""Owner-local transport for Anchor's separate, signed Apps Script deployment."""
import hashlib
import hmac
import json
import re
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from app.agent.tools import validate
from app.integrations.google_workspace import DeliveryUnknown, GoogleUnavailable, GoogleWorkspace


def configured_workspace(settings, *, transport=None):
    provider = AppsScriptWorkspace if settings.google_transport == "apps_script" else GoogleWorkspace
    return provider(settings, transport=transport)


def validate_endpoint(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"https://script\.google\.com/macros/s/[A-Za-z0-9_-]+/exec", value
    ):
        raise GoogleUnavailable("Use the deployed Anchor Apps Script /exec URL")
    return value


def signature(key, kind, text):
    return hmac.new(key.encode(), f"anchor-v1/{kind}\n{text}".encode(), hashlib.sha256).hexdigest()


class AppsScriptWorkspace:
    def __init__(self, settings, *, transport=None):
        self.settings = settings
        self.transport = transport

    def _config(self):
        try:
            config = json.loads(Path(self.settings.google_bridge_path).read_text(encoding="utf-8"))
            if not re.fullmatch("[0-9a-f]{64}", config["key"]) or config["user_id"] != self.settings.google_user_id:
                raise ValueError
            validate_endpoint(config["url"])
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise GoogleUnavailable("Complete the private Anchor Apps Script setup") from exc
        return config

    def status(self):
        try:
            verified = bool(self._config().get("verified_at"))
        except GoogleUnavailable:
            verified = False
        return {"external_actions_enabled": self.settings.external_actions_enabled and not self.settings.shared_demo,
                "shared_demo": self.settings.shared_demo, "gmail_authorized": verified, "calendar_authorized": verified,
                "connected_user_id": self.settings.google_user_id if verified else None, "setup_needed": not verified,
                "transport": "apps_script", "notice": "Account permissions reflect the last signed setup check."}

    def require_account(self, user_id):
        if self.settings.shared_demo or not self.settings.external_actions_enabled:
            raise GoogleUnavailable("External actions are disabled on this profile")
        if user_id != self.settings.google_user_id or not self._config().get("verified_at"):
            raise GoogleUnavailable("This workspace has no verified Apps Script connection")

    def check_connection(self):
        if self.settings.shared_demo:
            raise GoogleUnavailable("Use the private local profile for setup")
        result = self._request("check", {}, "anchor" + uuid.uuid4().hex)
        if result.get("status") != "authorized":
            raise GoogleUnavailable("The script owner has not authorized both services")

    def _request(self, action, payload, reference):
        config = self._config()
        body = json.dumps({"timestamp": int(time.time()), "reference": reference, "action": action,
                           "user": self.settings.google_user_id, "payload": payload}, ensure_ascii=False,
                          separators=(",", ":"))
        key = config["key"]
        request_signature = signature(key, "request", body)
        try:
            with httpx.Client(transport=self.transport, timeout=40, follow_redirects=False) as client:
                response = client.post(config["url"], json={"body": body, "mac": request_signature})
                # ContentService returns a one-time Google-hosted URL for the result.
                # Follow with an empty GET so the signed payload is sent exactly once.
                if response.status_code in (302, 303):
                    location = response.headers.get("location", "")
                    parts = urlsplit(location)
                    if parts.scheme != "https" or parts.netloc != "script.googleusercontent.com":
                        raise DeliveryUnknown("Unexpected Apps Script response redirect")
                    response = client.get(location)
            response.raise_for_status()
            envelope = response.json()
            receipt_text = envelope["body"]
            if not hmac.compare_digest(signature(key, "response", receipt_text), envelope["mac"]):
                raise DeliveryUnknown("Could not verify the Apps Script receipt")
            receipt = json.loads(receipt_text)
            if receipt["request_mac"] != request_signature:
                raise DeliveryUnknown("Apps Script receipt belongs to a different request")
            result = receipt["result"]
            if not isinstance(result, dict):
                raise ValueError
        except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
            raise DeliveryUnknown("Apps Script did not confirm the outcome") from exc
        if result.get("status") == "rejected":
            raise GoogleUnavailable("Apps Script rejected this request before execution")
        if result.get("status") == "unknown":
            raise DeliveryUnknown("Apps Script did not confirm the outcome")
        return result

    def send_email(self, user_id, draft, reference):
        self.require_account(user_id)
        result = self._request("send_email", validate("draft_email", draft), reference)
        if result != {"status": "accepted_by_mailapp"}:
            raise DeliveryUnknown("MailApp did not confirm acceptance")
        return {**result, "provider": "google_mailapp", "reference": reference,
                "recipient_delivery_confirmed": False}

    def create_event(self, user_id, event, reference):
        self.require_account(user_id)
        result = self._request("create_event", event, reference)
        if result.get("status") != "created" or not isinstance(result.get("event_id"), str) or not result["event_id"]:
            raise DeliveryUnknown("Calendar did not confirm event creation")
        return {"provider": "google_calendar_apps_script", "event_id": result["event_id"],
                "status": "created", "attendees_invited": False}
