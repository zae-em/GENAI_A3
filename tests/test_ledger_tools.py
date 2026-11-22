import pytest
from sqlalchemy import select

from app.agent.tools import decide_approval, execute
from app.core.clock import Clock
from app.memory import ledger
from app.models.db import session_scope
from app.models.schemas import Extraction
from app.models.tables import Message, Reminder
from app.scheduler.jobs import deliver


def proposal(session, text="today only", user_id="demo"):
    message = Message(user_id=user_id, channel="web", role="user", text=text, language="en",
                      timestamp="2026-11-22T10:00:00+05:00", tokens=3)
    session.add(message)
    session.flush()
    return ledger.propose(session, message, Extraction(is_instruction=True, kind="prohibition",
        action="cc", target="manager", scope_type="today", scope_phrase="today only"), "fixture")

def test_pending_confirmation_replacement_and_owner_checks(database):
    with session_scope(database) as session:
        first = proposal(session)
        assert not ledger.active(session, "demo", "2026-11-22T12:00:00+05:00")
        with pytest.raises(LookupError):
            ledger.decide(session, "another", first.id, "confirm", "2026-11-22T12:00:00+05:00")
        ledger.decide(session, "demo", first.id, "confirm", "2026-11-22T12:00:00+05:00")
        second = proposal(session)
        ledger.decide(session, "demo", second.id, "confirm", "2026-11-22T12:00:00+05:00")
        assert first.status == "replaced" and first.replaced_by_id == second.id
        assert len(ledger.active(session, "demo", "2026-11-22T12:00:00+05:00")) == 1

def test_email_approval_is_storage_only_and_rechecks_current_rules(database):
    clock = Clock(True)
    clock.set("2026-11-22T12:00:00+05:00")
    with session_scope(database) as session:
        call = execute(session, "demo", "web", "draft_email", {"to": ["colleague@example.test"],
            "cc": ["manager@example.test"], "subject": "Fictional draft", "body": "Authored test."}, clock)
        item = proposal(session)
        ledger.decide(session, "demo", item.id, "confirm", clock.now())
        decide_approval(session, "demo", call.id, "approve", clock)
        assert call.approval_status == "pending" and call.arguments_json["cc"] == []
        decide_approval(session, "demo", call.id, "approve", clock)
        assert call.approval_status == "approved_not_sent" and call.result["sent"] is False
        with pytest.raises(ValueError):
            decide_approval(session, "demo", call.id, "approve", clock)

def test_scheduler_persists_web_delivery_and_claim_is_idempotent(database):
    clock = Clock(True)
    clock.set("2026-11-22T12:00:00+05:00")
    with session_scope(database) as session:
        call = execute(session, "demo", "web", "set_reminder", {"text": "Fictional checklist", "when_phrase": "2 minutes"}, clock)
        identifier = call.result["reminder_id"]
        url = str(session.bind.url)
    deliver(identifier, url)
    deliver(identifier, url)
    with database() as session:
        assert session.get(Reminder, identifier).status == "delivered"
        assert len(list(session.scalars(select(Message).where(Message.text.like("Reminder:%"))))) == 1
