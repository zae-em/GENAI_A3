from datetime import timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.agent.tools import execute
from app.api.main import create_app
from app.channels.notifications import (
    BASE_URL,
    REMINDER_MESSAGE,
    TEST_MESSAGE,
    NotificationUnavailable,
    NtfyClient,
    configure,
)
from app.core.clock import Clock
from app.core.config import Settings
from app.models.db import Base, make_engine, session_scope
from app.models.tables import Message, Reminder
from app.scheduler.jobs import deliver


def transport_with_log(calls):
    def handler(request):
        calls.append(request)
        topic = request.url.path.strip("/").removesuffix("/json")
        if request.method == "POST":
            return httpx.Response(200, json={"event": "message", "id": "fixtureReceipt", "time": 1,
                "topic": topic, "message": request.content.decode("utf-8")})
        return httpx.Response(200, text='{"event":"message","id":"fixtureReceipt","time":1,'
            f'"topic":"{topic}","message":"{TEST_MESSAGE}"}}\n')
    return httpx.MockTransport(handler)

def demo_clock():
    clock = Clock(True)
    clock.set("2026-11-22T12:00:00+05:00")
    return clock

def test_publisher_uses_fixed_host_and_generic_payload_only():
    calls = []
    notifier = NtfyClient(transport_with_log(calls))
    topic = "anchor-" + "a"*32
    receipt = notifier.publish(topic, test=True)
    assert notifier.read_back(topic, receipt, test=True)
    assert str(calls[0].url) == BASE_URL + "/" + topic
    assert calls[0].content.decode() == TEST_MESSAGE
    assert "authorization" not in calls[0].headers
    with pytest.raises(ValueError):
        notifier.publish("../../another-user")
    assert len(calls) == 2

def test_network_failure_is_sanitized_and_never_automatically_retried():
    calls = []
    def fail(request):
        calls.append(request)
        raise httpx.ReadTimeout("Uncertain network outcome", request=request)
    with pytest.raises(NotificationUnavailable) as exc:
        NtfyClient(httpx.MockTransport(fail)).publish("anchor-" + "b"*32)
    assert "anchor-" not in str(exc.value)
    assert len(calls) == 1

def test_preferences_require_consent_and_isolate_user_inboxes(tmp_path):
    url = f"sqlite:///{(tmp_path/'api.db').as_posix()}"
    engine = make_engine(url)
    Base.metadata.create_all(engine)
    calls = []
    settings = Settings(database_url=url, api_key="fixture-key", allowed_web_users="demo,other")
    app = create_app(settings, clock=demo_clock(), notification_client=NtfyClient(transport_with_log(calls)))
    with TestClient(app) as client:
        client.headers.update({"X-API-Key": "fixture-key", "X-User-ID": "demo"})
        assert client.post("/notifications", json={"enabled": True}).status_code == 422
        prepared = client.post("/notifications", json={"enabled": False}).json()
        assert not prepared["enabled"] and not calls
        assert client.post("/notifications/test", json={"send_generic_test": True}).status_code == 422
        enabled = client.post("/notifications", json={"enabled": True, "accept_public_topic": True}).json()
        assert enabled["subscribe_url"] == prepared["subscribe_url"] and not calls
        assert client.get("/notifications", headers={"X-User-ID": "other"}).json()["subscribe_url"] is None
        assert client.post("/notifications/test", headers={"X-User-ID": "other"},
                           json={"send_generic_test": True}).status_code == 422
        result = client.post("/notifications/test", json={"send_generic_test": True}).json()
        assert result["read_back_verified"] and not result["browser_display_confirmed"]
        assert len(calls) == 2
        assert client.post("/notifications", json={"enabled": True, "accept_public_topic": True,
                                                  "topic": "another-user"}).status_code == 422
    engine.dispose()

def test_due_reminder_reaches_external_service_once_with_private_text_kept_local(database):
    clock, calls = demo_clock(), []
    notifier = NtfyClient(transport_with_log(calls))
    with session_scope(database) as session:
        configure(session, "demo", True, True, clock.now())
        call = execute(session, "demo", "web", "set_reminder", {
            "text": "Fictional private manuscript review", "when_phrase": "2 minutes"}, clock)
        identifier, url = call.result["reminder_id"], str(session.bind.url)
    deliver(identifier, url, notifier, clock.now())
    assert calls == []  # Cannot deliver before the scheduled time, even if invoked directly.
    deliver(identifier, url, notifier, clock.now()+timedelta(minutes=3))
    deliver(identifier, url, notifier, clock.now()+timedelta(minutes=3))
    assert len(calls) == 1 and calls[0].content.decode() == REMINDER_MESSAGE
    assert b"manuscript" not in calls[0].content
    with database() as session:
        reminder = session.get(Reminder, identifier)
        assert reminder.status == "delivered" and reminder.notification_status == "accepted_by_service"
        assert reminder.notification_receipt == "fixtureReceipt"
        messages = list(session.scalars(select(Message)))
        assert len(messages) == 1 and "private manuscript" in messages[0].text

def test_disconnect_revokes_queued_alert_even_after_reconnect(database):
    clock, calls = demo_clock(), []
    with session_scope(database) as session:
        original_topic = configure(session, "demo", True, True, clock.now()).topic
        call = execute(session, "demo", "web", "set_reminder", {"text": "Fictional check", "when_phrase": "2 minutes"}, clock)
        identifier, url = call.result["reminder_id"], str(session.bind.url)
        configure(session, "demo", False, False, clock.now())
        new = configure(session, "demo", True, True, clock.now())
        assert new.topic != original_topic
    deliver(identifier, url, NtfyClient(transport_with_log(calls)), clock.now()+timedelta(minutes=3))
    with database() as session:
        assert session.get(Reminder, identifier).notification_status == "disabled"
    assert calls == []

def test_external_failure_retains_local_delivery_without_duplicate_retry(database):
    clock = demo_clock()
    with session_scope(database) as session:
        configure(session, "demo", True, True, clock.now())
        call = execute(session, "demo", "web", "set_reminder", {"text": "Fictional check", "when_phrase": "2 minutes"}, clock)
        identifier, url = call.result["reminder_id"], str(session.bind.url)
    calls = []
    def fail(request):
        calls.append(request)
        return httpx.Response(503, text="Unavailable")
    notifier = NtfyClient(httpx.MockTransport(fail))
    deliver(identifier, url, notifier, clock.now()+timedelta(minutes=3))
    deliver(identifier, url, notifier, clock.now()+timedelta(minutes=3))
    with database() as session:
        reminder = session.get(Reminder, identifier)
        assert reminder.status == "delivered" and reminder.notification_status == "unconfirmed"
        assert len(list(session.scalars(select(Message)))) == 1
    assert len(calls) == 1

def test_enabling_alerts_does_not_publish_old_unsubscribed_reminders(database):
    clock, calls = demo_clock(), []
    with session_scope(database) as session:
        call = execute(session, "demo", "web", "set_reminder", {"text": "Fictional check", "when_phrase": "2 minutes"}, clock)
        identifier, url = call.result["reminder_id"], str(session.bind.url)
        configure(session, "demo", True, True, clock.now())
    deliver(identifier, url, NtfyClient(transport_with_log(calls)), clock.now()+timedelta(minutes=3))
    assert calls == []
