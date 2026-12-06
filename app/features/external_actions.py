"""Explicit review, current-rule checks and persisted no-blind-retry external execution."""
import hashlib
import json
import time
import uuid
from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.agent.guard import check
from app.core.clock import aware
from app.features.editing import ConflictError
from app.integrations.google_workspace import DeliveryUnknown, GoogleUnavailable
from app.memory import ledger
from app.models.db import session_scope
from app.models.tables import CalendarProposal, ExternalAction, ToolCall


def review_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def calendar_payload(row):
    return {key: getattr(row, key) for key in ("summary", "description", "start_at", "end_at")}


def prepare_calendar(session, user_id, body, now):
    start, end = aware(body.start_at), aware(body.end_at)
    if start <= now or end <= start:
        raise ValueError("Choose a future start and a later end time, with an explicit timezone")
    row = CalendarProposal(user_id=user_id, summary=body.summary.strip(), description=body.description,
                           start_at=start.isoformat(), end_at=end.isoformat(), status="pending", created_at=now.isoformat())
    if not row.summary:
        raise ValueError("Event title cannot be blank")
    session.add(row)
    session.flush()
    return row


def perform(sessions, user_id, source_id, kind, confirmation, clock, provider):
    provider.require_account(user_id)
    with session_scope(sessions) as session:
        previous = session.scalar(select(ExternalAction).where(ExternalAction.user_id == user_id,
                                  ExternalAction.kind == kind, ExternalAction.source_id == source_id))
        if previous:
            if previous.status == "succeeded":
                return {"status": "already_completed", "receipt": previous.result_json}
            raise ConflictError("An external attempt already exists. Inspect its outcome before any further action")
        if kind == "gmail_send":
            source = session.scalar(select(ToolCall).where(ToolCall.id == source_id, ToolCall.user_id == user_id,
                                                          ToolCall.tool == "draft_email"))
            if source is None:
                raise LookupError("Draft not found")
            payload = source.arguments_json
            if confirmation.review_hash != review_hash(payload):
                raise ConflictError("The displayed draft changed. Review it again")
            if source.approval_status != "approved_not_sent":
                raise ValueError("Approve this draft before requesting a separate external send")
            guard = check("draft_email", payload, ledger.active(session, user_id, clock.now()), clock.now())
            if not guard.allowed:
                raise ValueError("Current instructions block sending this draft")
            if guard.arguments != payload:
                source.arguments_json, source.guard_result = guard.arguments, asdict(guard)
                source.approval_status = "pending"
                source.result = {"status": "changed_since_review", "sent": False, "draft": guard.arguments}
                return {"status": "needs_review", "message": "Current rules changed the draft; review and approve it again"}
        else:
            source = session.scalar(select(CalendarProposal).where(CalendarProposal.id == source_id,
                                                                   CalendarProposal.user_id == user_id))
            if source is None:
                raise LookupError("Calendar proposal not found")
            payload = calendar_payload(source)
            if source.status != "pending" or confirmation.review_hash != review_hash(payload):
                raise ConflictError("The event changed or has already been decided")
            if aware(source.start_at) <= clock.now():
                raise ValueError("The event start has passed. Prepare a new event")
        action = ExternalAction(user_id=user_id, kind=kind, source_id=source_id,
                                request_hash=review_hash(payload), provider_reference="anchor" + uuid.uuid4().hex,
                                status="sending", result_json={}, created_at=clock.now().isoformat(),
                                updated_at=clock.now().isoformat(), latency_ms=0)
        session.add(action)
        try:
            session.flush()
        except IntegrityError as exc:
            raise ConflictError("Another external attempt already claimed this request") from exc
        identifier, reference = action.id, action.provider_reference
    started = time.perf_counter()
    status, receipt = "unknown", {"status": "unconfirmed"}
    try:
        receipt = (provider.send_email(user_id, payload, reference) if kind == "gmail_send"
                   else provider.create_event(user_id, payload, reference))
        status = "succeeded"
    except DeliveryUnknown:
        receipt = {"status": "unknown", "message": "No confirmed outcome. Check the external account; automatic retry is disabled"}
    except GoogleUnavailable:
        status, receipt = "failed", {"status": "failed", "message": "Google rejected the action or account setup is unavailable"}
    except Exception:
        receipt = {"status": "unknown", "message": "Unexpected interruption; no success or safe retry is assumed"}
    with session_scope(sessions) as session:
        action = session.get(ExternalAction, identifier)
        action.status, action.result_json = status, receipt
        action.latency_ms, action.updated_at = (time.perf_counter() - started) * 1000, clock.now().isoformat()
        if status == "succeeded":
            if kind == "gmail_send":
                source = session.get(ToolCall, source_id)
                source.approval_status = "sent"
                source.result = {"status": "accepted_by_gmail", "sent": True, "receipt": receipt,
                                 "recipient_delivery_confirmed": False}
            else:
                session.get(CalendarProposal, source_id).status = "published"
    return {"status": status, "external_action_id": identifier, "receipt": receipt}
