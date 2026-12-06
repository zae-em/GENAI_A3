import base64
import json
from datetime import datetime, timedelta, timezone
from email import message_from_bytes

import httpx
import pytest
from sqlalchemy import select

from app.agent.tools import decide_approval, execute
from app.core.clock import Clock
from app.core.config import Settings
from app.features.contracts import CalendarRequest, ExternalConfirmation
from app.features.editing import ConflictError
from app.features.external_actions import calendar_payload, perform, prepare_calendar, review_hash
from app.integrations.google_workspace import CALENDAR_SCOPE, GMAIL_SCOPE, GoogleUnavailable, GoogleWorkspace
from app.memory import ledger
from app.models.db import session_scope
from app.models.schemas import Extraction
from app.models.tables import ExternalAction, Message


@pytest.fixture
def connected(tmp_path):
    token = tmp_path / "tokens.json"
    token.write_text(json.dumps({"access_token": "fictional-token", "scope": f"{GMAIL_SCOPE} {CALENDAR_SCOPE}",
                                 "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()}))
    settings = Settings(external_actions_enabled=True, google_token_path=str(token), google_user_id="demo")
    calls = []
    def handler(request):
        calls.append(request)
        if "gmail.googleapis.com" in str(request.url):
            return httpx.Response(200, json={"id": "fictional-receipt"})
        return httpx.Response(200, json={"id": json.loads(request.content)["id"],
                                         "htmlLink": "https://calendar.google.com/fictional"})
    return GoogleWorkspace(settings, transport=httpx.MockTransport(handler)), calls


@pytest.fixture
def clock():
    clock = Clock(True)
    clock.set("2026-11-22T12:00:00+05:00")
    return clock


def approved_draft(database, clock, *, approved=True):
    with session_scope(database) as session:
        draft = execute(session, "demo", "web", "draft_email", {"to": ["colleague@example.test"],
                        "cc": ["manager@example.test"], "subject": "Authored fixture", "body": "Fictional content"}, clock)
        if approved:
            decide_approval(session, "demo", draft.id, "approve", clock)
        return draft.id, ExternalConfirmation(confirm_external_action=True, review_hash=review_hash(draft.arguments_json))


def test_gmail_send_is_separate_owned_approved_and_not_duplicated(database, connected, clock):
    provider, calls = connected
    identifier, confirmation = approved_draft(database, clock, approved=False)
    with pytest.raises(ValueError, match="Approve"):
        perform(database, "demo", identifier, "gmail_send", confirmation, clock, provider)
    with session_scope(database) as session:
        decide_approval(session, "demo", identifier, "approve", clock)
    with pytest.raises(GoogleUnavailable):
        perform(database, "other", identifier, "gmail_send", confirmation, clock, provider)
    assert calls == []
    result = perform(database, "demo", identifier, "gmail_send", confirmation, clock, provider)
    assert result["status"] == "succeeded" and result["receipt"]["recipient_delivery_confirmed"] is False
    again = perform(database, "demo", identifier, "gmail_send", confirmation, clock, provider)
    assert again["status"] == "already_completed" and len(calls) == 1
    raw = json.loads(calls[0].content)["raw"]
    message = message_from_bytes(base64.urlsafe_b64decode(raw))
    assert message["To"] == "colleague@example.test" and message["Cc"] == "manager@example.test"
    assert "Fictional content" in message.get_payload()


def test_new_rule_requires_reapproval_before_any_google_send(database, connected, clock):
    provider, calls = connected
    identifier, confirmation = approved_draft(database, clock)
    with session_scope(database) as session:
        message = Message(user_id="demo", role="user", channel="web", text="Do not CC the manager today",
                          language="en", timestamp=clock.now().isoformat(), tokens=0, forwarded=False)
        session.add(message)
        session.flush()
        rule = ledger.propose(session, message, Extraction(is_instruction=True, kind="prohibition", action="cc",
                              target="manager", scope_type="today", scope_phrase="today"), "fixture")
        ledger.decide(session, "demo", rule.id, "confirm", clock.now())
    assert perform(database, "demo", identifier, "gmail_send", confirmation, clock, provider)["status"] == "needs_review"
    assert calls == []


def test_calendar_requires_exact_review_future_timezone_and_single_publish(database, connected, clock):
    provider, calls = connected
    with session_scope(database) as session:
        with pytest.raises(ValueError, match="timezone"):
            prepare_calendar(session, "demo", CalendarRequest(summary="Fixture", start_at="2026-11-23T14:00:00",
                                                              end_at="2026-11-23T15:00:00"), clock.now())
        row = prepare_calendar(session, "demo", CalendarRequest(summary="Fictional event", description="Authored fixture",
            start_at="2026-11-23T14:00:00+05:00", end_at="2026-11-23T15:00:00+05:00"), clock.now())
        identifier, digest = row.id, review_hash(calendar_payload(row))
    with pytest.raises(ConflictError):
        perform(database, "demo", identifier, "calendar_publish",
                ExternalConfirmation(confirm_external_action=True, review_hash="0" * 64), clock, provider)
    result = perform(database, "demo", identifier, "calendar_publish",
                     ExternalConfirmation(confirm_external_action=True, review_hash=digest), clock, provider)
    assert result["status"] == "succeeded" and result["receipt"]["attendees_invited"] is False
    assert len(calls) == 1 and calls[0].url.params["sendUpdates"] == "none"
    assert "attendees" not in json.loads(calls[0].content)


def test_uncertain_send_is_persisted_and_never_blindly_retried(database, connected, clock):
    original, _ = connected
    calls = []
    def timeout(request):
        calls.append(request)
        raise httpx.ReadTimeout("Fictional interrupted receipt")
    provider = GoogleWorkspace(original.settings, transport=httpx.MockTransport(timeout))
    identifier, confirmation = approved_draft(database, clock)
    result = perform(database, "demo", identifier, "gmail_send", confirmation, clock, provider)
    assert result["status"] == "unknown"
    with pytest.raises(ConflictError):
        perform(database, "demo", identifier, "gmail_send", confirmation, clock, provider)
    assert len(calls) == 1
    with database() as session:
        assert session.scalar(select(ExternalAction)).status == "unknown"


def test_public_profile_blocks_google_even_when_owner_configuration_enabled(connected):
    provider, calls = connected
    provider.settings.shared_demo = True
    with pytest.raises(GoogleUnavailable, match="disabled"):
        provider.send_email("demo", {"to": ["fixture@example.test"], "cc": [], "subject": "Fixture", "body": "Fixture"}, "fixture")
    assert calls == [] and not provider.status()["external_actions_enabled"]


def test_crashed_claim_cannot_be_replayed(database, connected, clock):
    provider, calls = connected
    identifier, confirmation = approved_draft(database, clock)
    with session_scope(database) as session:
        session.add(ExternalAction(user_id="demo", kind="gmail_send", source_id=identifier,
                    request_hash=confirmation.review_hash, provider_reference="anchorfixture", status="sending",
                    result_json={}, created_at=clock.now().isoformat(), updated_at=clock.now().isoformat(), latency_ms=0))
    with pytest.raises(ConflictError):
        perform(database, "demo", identifier, "gmail_send", confirmation, clock, provider)
    assert calls == []
