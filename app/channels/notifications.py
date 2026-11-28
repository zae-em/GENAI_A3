"""Accountless ntfy integration. User text and identifiers never enter an outbound payload."""
from __future__ import annotations

import json
import re
import secrets
from dataclasses import dataclass

import httpx
from sqlalchemy import select

from app.models.tables import NotificationSubscription

BASE_URL = "https://ntfy.sh"
REMINDER_MESSAGE = "Your Anchor reminder is due. Open your local Anchor app to read it."
TEST_MESSAGE = "Anchor setup test: browser reminder integration is connected."
CONSENT_VERSION = "generic_public_notifications_v1"
# Previously consented inboxes keep their opaque routing address after the product rename.
TOPIC_PATTERN = re.compile(r"(?:anchor|yaad)-[A-Za-z0-9_-]{32}\Z")

class NotificationUnavailable(RuntimeError):
    pass

@dataclass(frozen=True)
class Receipt:
    message_id: str
    published_at: int

def new_topic():
    # A local random routing identifier, not a registered account, reserved topic or API token.
    return "anchor-" + secrets.token_urlsafe(24)

def subscription(session, user_id):
    return session.scalar(select(NotificationSubscription).where(NotificationSubscription.user_id == user_id))

def preferences(session, user_id):
    item = subscription(session, user_id)
    return {"provider": "ntfy", "enabled": bool(item and item.enabled),
            "subscribe_url": f"{BASE_URL}/{item.topic}" if item else None,
            "payload": REMINDER_MESSAGE, "test_payload": TEST_MESSAGE,
            "public_topic": True, "needs_account": False, "needs_api_token": False}

def configure(session, user_id, enabled, accept_public_topic, now):
    if enabled and not accept_public_topic:
        raise ValueError("Public-topic consent is required")
    item = subscription(session, user_id)
    if item is None:
        item = NotificationSubscription(user_id=user_id, topic=new_topic(), enabled=False,
            created_at=now.isoformat(), updated_at=now.isoformat())
        session.add(item)
    elif item.enabled and not enabled:
        # Rotate on disconnect so an old queued reminder cannot regain permission on reconnect.
        item.topic = new_topic()
    item.enabled = enabled
    item.consent_version = CONSENT_VERSION if enabled else None
    item.updated_at = now.isoformat()
    session.flush()
    return item

def permitted_topic(session, user_id, requested_topic):
    item = subscription(session, user_id)
    return bool(item and item.enabled and item.consent_version == CONSENT_VERSION
                and item.topic == requested_topic and TOPIC_PATTERN.fullmatch(requested_topic or ""))

class NtfyClient:
    def __init__(self, transport=None):
        self.transport = transport

    def publish(self, topic, *, test=False):
        if not TOPIC_PATTERN.fullmatch(topic):
            raise ValueError("Invalid notification topic")
        message = TEST_MESSAGE if test else REMINDER_MESSAGE
        try:
            # No retries: an uncertain network outcome must not cause duplicate external alerts.
            with httpx.Client(timeout=20, transport=self.transport, follow_redirects=False) as client:
                response = client.post(f"{BASE_URL}/{topic}", content=message.encode("utf-8"), headers={
                    "Content-Type": "text/plain; charset=utf-8", "Title": "Anchor reminder",
                    "Tags": "alarm_clock"})
                response.raise_for_status()
                body = response.json()
                identifier = body.get("id", "")
                if (body.get("event") != "message" or body.get("topic") != topic
                        or body.get("message") != message or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", identifier)
                        or not isinstance(body.get("time"), int)):
                    raise ValueError("Unexpected notification acknowledgement")
                return Receipt(identifier, body["time"])
        except (httpx.HTTPError, ValueError) as exc:
            # Never put the topic URL, private routing value, or raw request in an exception/log.
            raise NotificationUnavailable("External notification delivery was not confirmed") from exc

    def read_back(self, topic, receipt, *, test=False):
        if not TOPIC_PATTERN.fullmatch(topic):
            raise ValueError("Invalid notification topic")
        message = TEST_MESSAGE if test else REMINDER_MESSAGE
        try:
            with httpx.Client(timeout=20, transport=self.transport, follow_redirects=False) as client:
                response = client.get(f"{BASE_URL}/{topic}/json", params={
                    "poll": "1", "id": receipt.message_id})
                response.raise_for_status()
                return any((entry := json.loads(line)).get("id") == receipt.message_id
                           and entry.get("topic") == topic and entry.get("message") == message
                           and entry.get("event") == "message" for line in response.text.splitlines() if line.strip())
        except (httpx.HTTPError, ValueError) as exc:
            raise NotificationUnavailable("The notification inbox could not be checked") from exc
