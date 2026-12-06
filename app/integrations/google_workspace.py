"""Google REST adapter. Never authorizes or sends on its own, and never prints tokens."""
import base64
import json
import os
import threading
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path

import httpx

from app.agent.tools import validate

GMAIL_SCOPE = "https://www.googleapis.com/auth/gmail.send"
CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.events.owned"
SCOPES = [GMAIL_SCOPE, CALENDAR_SCOPE]


class GoogleUnavailable(RuntimeError):
    pass


class DeliveryUnknown(GoogleUnavailable):
    pass


def write_private_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle)
    if os.name != "nt":
        temporary.chmod(0o600)
    os.replace(temporary, path)


class GoogleWorkspace:
    def __init__(self, settings, *, transport=None):
        self.settings = settings
        self.transport = transport
        self._lock = threading.Lock()

    def status(self):
        path = Path(self.settings.google_token_path)
        try:
            stored = json.loads(path.read_text(encoding="utf-8"))
            scopes = set(stored.get("scope", "").split())
        except (OSError, ValueError):
            scopes = set()
        permitted = self.settings.external_actions_enabled and not self.settings.shared_demo
        return {"external_actions_enabled": permitted, "shared_demo": self.settings.shared_demo,
                "gmail_authorized": GMAIL_SCOPE in scopes, "calendar_authorized": CALENDAR_SCOPE in scopes,
                "connected_user_id": self.settings.google_user_id if scopes else None,
                "setup_needed": not set(SCOPES).issubset(scopes),
                "notice": "Local account connection only; shared public demo cannot send or publish events"}

    def require_account(self, user_id):
        if not self.settings.external_actions_enabled or self.settings.shared_demo:
            raise GoogleUnavailable("External actions are disabled. Complete the owner-approved local setup")
        if user_id != self.settings.google_user_id:
            raise GoogleUnavailable("This workspace is not connected to the Google account")

    def access_token(self, user_id, required_scope):
        self.require_account(user_id)
        with self._lock:
            try:
                stored = json.loads(Path(self.settings.google_token_path).read_text(encoding="utf-8"))
                if required_scope not in stored.get("scope", "").split():
                    raise GoogleUnavailable("The required Google permission is not granted")
                expiry = datetime.fromisoformat(stored["expires_at"])
                if expiry.tzinfo is None:
                    raise ValueError("Missing token timezone")
                if expiry > datetime.now(timezone.utc) + timedelta(seconds=60):
                    return stored["access_token"]
                config = json.loads(Path(self.settings.google_client_path).read_text(encoding="utf-8"))["installed"]
            except (OSError, KeyError, ValueError) as exc:
                raise GoogleUnavailable("Google connection is missing or invalid. Run the local setup") from exc
            try:
                with httpx.Client(transport=self.transport, timeout=30) as client:
                    result = client.post("https://oauth2.googleapis.com/token", data={
                        "client_id": config["client_id"], "client_secret": config.get("client_secret", ""),
                        "refresh_token": stored.get("refresh_token", ""), "grant_type": "refresh_token"})
                result.raise_for_status()
                tokens = result.json()
                stored.update(access_token=tokens["access_token"], expires_at=(datetime.now(timezone.utc)
                              + timedelta(seconds=int(tokens["expires_in"]))).isoformat())
                write_private_json(self.settings.google_token_path, stored)
                return stored["access_token"]
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                raise GoogleUnavailable("Google connection could not be refreshed. Reconnect the account") from exc

    def _request(self, method, url, user_id, scope, *, payload=None, params=None):
        token = self.access_token(user_id, scope)
        try:
            with httpx.Client(transport=self.transport, timeout=40) as client:
                response = client.request(method, url, headers={"Authorization": "Bearer " + token},
                                          json=payload, params=params)
        except httpx.HTTPError as exc:
            raise DeliveryUnknown("Google did not confirm the outcome. Do not resend automatically") from exc
        if response.status_code >= 500:
            raise DeliveryUnknown("Google did not confirm the outcome. Check the external account")
        if response.status_code >= 400:
            raise GoogleUnavailable(f"Google rejected the request (HTTP {response.status_code}); no success is claimed")
        try:
            return response.json()
        except ValueError as exc:
            raise DeliveryUnknown("Google returned an unreadable outcome") from exc

    def send_email(self, user_id, draft, reference):
        draft = validate("draft_email", draft)
        message = EmailMessage()
        message["To"] = ", ".join(draft["to"])
        if draft["cc"]:
            message["Cc"] = ", ".join(draft["cc"])
        message["Subject"] = draft["subject"]
        message["Message-ID"] = f"<{reference}@anchor.local>"
        message.set_content(draft["body"])
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        result = self._request("POST", "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                               user_id, GMAIL_SCOPE, payload={"raw": raw})
        if not result.get("id"):
            raise DeliveryUnknown("Google did not return a message receipt")
        return {"provider": "gmail", "message_id": result["id"], "status": "accepted_by_gmail",
                "recipient_delivery_confirmed": False}

    def create_event(self, user_id, event, reference):
        result = self._request("POST", "https://www.googleapis.com/calendar/v3/calendars/primary/events",
                               user_id, CALENDAR_SCOPE, payload={"id": reference, "summary": event["summary"],
                                   "description": event["description"],
                                   "start": {"dateTime": event["start_at"]}, "end": {"dateTime": event["end_at"]},
                                   "guestsCanInviteOthers": False}, params={"sendUpdates": "none"})
        if result.get("id") != reference:
            raise DeliveryUnknown("Google did not return the expected calendar event receipt")
        return {"provider": "google_calendar", "event_id": result["id"], "status": "created",
                "html_link": result.get("htmlLink"), "attendees_invited": False}
