import json
import secrets
import threading
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm.exc import StaleDataError

from app.agent.loop import Agent
from app.agent.tools import decide_approval
from app.channels.notifications import (
    NotificationUnavailable,
    NtfyClient,
    configure,
    preferences,
    subscription,
)
from app.core.clock import Clock
from app.core.config import ROOT, get_settings
from app.features.audit import audit_coverage
from app.features.contracts import CalendarRequest, ExternalConfirmation, InstructionEdit, TaskUpdate
from app.features.editing import ConflictError, decide_edit, list_instructions, owned_instruction, update_task
from app.features.exports import calendar_file, email_file
from app.features.external_actions import calendar_payload, perform, prepare_calendar, review_hash
from app.integrations.apps_script import configured_workspace
from app.integrations.google_workspace import GoogleUnavailable
from app.llm.client import ContextBudgetError, ModelClient, ModelUnavailable
from app.memory import ledger
from app.memory.compactor import Compactor
from app.memory.extractor import ExtractionUncertain, Extractor
from app.models.db import factory, make_engine, session_scope
from app.models.schemas import (
    ApprovalDecision,
    ChatRequest,
    ClockUpdate,
    InstructionDecision,
    NotificationPreferences,
    NotificationTest,
)
from app.models.tables import (
    AuditEvent,
    CalendarProposal,
    ExternalAction,
    Instruction,
    InstructionEditLink,
    Message,
    ModelCall,
    Reminder,
    Task,
    ToolCall,
)


def serialise(row):
    return {c.name: getattr(row, c.name) for c in row.__table__.columns}

def create_app(settings=None, model_client=None, clock=None, notification_client=None, google_client=None):
    settings = settings or get_settings()
    engine = make_engine(settings.database_url)
    sessions = factory(engine)
    clock = clock or Clock(settings.demo_clock_enabled)
    client = model_client or ModelClient(settings, sessions, clock)
    compactor = Compactor(client, settings, clock)
    extractor = Extractor(client)
    agent = Agent(client, settings, compactor, clock)
    notifier = notification_client or NtfyClient()
    workspace = google_client or configured_workspace(settings)
    locks = defaultdict(threading.Lock)

    @asynccontextmanager
    async def lifespan(application):
        from sqlalchemy import inspect
        if not inspect(engine).has_table("messages"):
            raise RuntimeError("Database is not initialized. Run: python scripts/init_db.py")
        yield
        engine.dispose()

    app = FastAPI(title="Anchor", version="0.1.0", lifespan=lifespan)
    app.state.sessions, app.state.clock, app.state.client = sessions, clock, client

    def user(x_api_key: str = Header(default=""), x_user_id: str = Header(default="demo")):
        if not settings.api_key or not secrets.compare_digest(x_api_key, settings.api_key):
            raise HTTPException(401, "Valid local API credentials are required")
        if not settings.permits_user(x_user_id):
            raise HTTPException(403, "This user is not allow-listed")
        return x_user_id

    def administrator(x_admin_key: str = Header(default="")):
        if not settings.admin_key or not secrets.compare_digest(x_admin_key, settings.admin_key):
            raise HTTPException(403, "Administrator credentials required")

    @app.exception_handler(ModelUnavailable)
    async def model_error(request: Request, exc):
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=503, content={"detail": str(exc), "fallback": "ask_user"})

    @app.exception_handler(NotificationUnavailable)
    async def notification_error(request: Request, exc):
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=502, content={"detail": str(exc)})

    @app.exception_handler(GoogleUnavailable)
    async def google_error(request: Request, exc):
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.exception_handler(ValueError)
    async def value_error(request: Request, exc):
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(ConflictError)
    @app.exception_handler(StaleDataError)
    async def conflict(request: Request, exc):
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=409, content={"detail": "The record changed. Reload it before continuing"})

    @app.exception_handler(LookupError)
    async def missing(request: Request, exc):
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.get("/health")
    def health():
        return {"status": "ok", "model": settings.model, "timezone": "Asia/Karachi",
                "model_assets_ready": Path(settings.tokenizer_path, "tokenizer.json").is_file(),
                "external_integration": "ntfy browser reminders",
                "demo_clock_enabled": settings.demo_clock_enabled}

    def handle_chat(body: ChatRequest, user_id, *, action_only=False):
        with locks[user_id]:
            now = clock.now().isoformat()
            # Commit the incoming message before any model call opens its separate logging transaction.
            with session_scope(sessions) as session:
                message = Message(user_id=user_id, role="user", text=body.text, language=body.language,
                                  channel=body.channel, timestamp=now, tokens=0, forwarded=body.forwarded)
                session.add(message)
                session.flush()
                message_id = message.id
            result = {}
            if body.forwarded:
                result = {"reply": "Forwarded text was stored as data. State an instruction or action in your own message."}
            else:
                try:
                    extraction, version = (None, None) if action_only else extractor.extract(body.text, body.language, user_id)
                    if extraction is not None and extraction.is_instruction:
                        with session_scope(sessions) as session:
                            message = session.get(Message, message_id)
                            item = ledger.propose(session, message, extraction, version)
                            result = {"reply": ledger.confirmation(item), "instruction": ledger.serialise(item, clock.now())}
                    else:
                        with session_scope(sessions) as session:
                            compactor.compact(session, user_id)
                        with session_scope(sessions) as session:
                            result = agent.turn(session, user_id, body.channel)
                except (ExtractionUncertain, ValueError) as exc:
                    if isinstance(exc, ContextBudgetError):
                        raise
                    result = {"reply": str(exc), "needs_clarification": True}
            with session_scope(sessions) as session:
                session.add(Message(user_id=user_id, role="assistant", text=result["reply"], language=body.language,
                                    channel=body.channel, timestamp=clock.now().isoformat(), tokens=0))
            return result

    @app.post("/chat")
    def chat(body: ChatRequest, user_id=Depends(user)):
        return handle_chat(body, user_id)

    @app.post("/actions")
    def action_request(body: ChatRequest, user_id=Depends(user)):
        # The person explicitly chose a one-off action. This route still uses
        # schema validation, the actual ledger guard and draft approval.
        return handle_chat(body, user_id, action_only=True)

    @app.get("/messages")
    def messages(user_id=Depends(user)):
        with sessions() as session:
            return [serialise(x) for x in session.scalars(select(Message).where(Message.user_id == user_id)
                                                        .order_by(Message.id))]

    @app.get("/instructions")
    def instructions(user_id=Depends(user)):
        with sessions() as session:
            return list_instructions(session, user_id, clock.now())

    @app.post("/instructions/{item_id}/edit")
    def edit_instruction(item_id: int, body: InstructionEdit, user_id=Depends(user)):
        with locks[user_id]:
            with sessions() as session:
                original = owned_instruction(session, user_id, item_id)
                if original.version != body.expected_version:
                    raise ConflictError("The original instruction changed")
                if original.status != "active":
                    raise ValueError("Only confirmed rules can be edited")
            extraction, version = extractor.extract(body.text, body.language, user_id)
            if not extraction.is_instruction:
                raise ValueError("No lasting instruction was detected; the original rule is unchanged")
            with session_scope(sessions) as session:
                original = owned_instruction(session, user_id, item_id)
                if original.version != body.expected_version or original.status != "active":
                    raise ConflictError("The original instruction changed during interpretation")
                message = Message(user_id=user_id, role="user", channel="web", text=body.text,
                                  language=body.language, timestamp=clock.now().isoformat(), tokens=0, forwarded=False)
                session.add(message)
                session.flush()
                proposed = ledger.propose(session, message, extraction, version)
                session.add(InstructionEditLink(user_id=user_id, original_id=item_id, proposed_id=proposed.id,
                                                expected_version=body.expected_version))
                return {"reply": ledger.confirmation(proposed), "instruction": ledger.serialise(proposed, clock.now()),
                        "editing_instruction_id": item_id, "original_remains_active_until_confirmation": True}

    @app.post("/instructions/{item_id}/decision")
    def instruction_decision(item_id: int, body: InstructionDecision, user_id=Depends(user)):
        with locks[user_id], session_scope(sessions) as session:
            item = decide_edit(session, user_id, item_id, body.decision)
            if item is None:
                item = ledger.decide(session, user_id, item_id, body.decision, clock.now(), body.replace_id)
            session.flush()
            return ledger.serialise(item, clock.now())

    @app.delete("/instructions/{item_id}")
    def delete_instruction(item_id: int, user_id=Depends(user)):
        with locks[user_id], session_scope(sessions) as session:
            item = session.scalar(select(Instruction).where(Instruction.id == item_id, Instruction.user_id == user_id))
            if item is None:
                raise LookupError("Instruction not found")
            item.status, item.source_text, item.value, item.condition_text = "deleted", "[deleted]", None, None
            return {"status": "deleted", "note": "Source conversation remains until you clear the chat"}

    @app.get("/approvals")
    def approvals(user_id=Depends(user)):
        with sessions() as session:
            return [serialise(x) | {"review_hash": review_hash(x.arguments_json)} for x in session.scalars(select(ToolCall).where(
                ToolCall.user_id == user_id, ToolCall.tool == "draft_email").order_by(ToolCall.id.desc()))]

    @app.post("/approvals/{call_id}")
    def approval(call_id: int, body: ApprovalDecision, user_id=Depends(user)):
        with locks[user_id], session_scope(sessions) as session:
            return serialise(decide_approval(session, user_id, call_id, body.decision, clock))

    @app.get("/integrations/google")
    def google_status(user_id=Depends(user)):
        result = workspace.status()
        if user_id != settings.google_user_id:
            result = {"external_actions_enabled": False, "setup_needed": True,
                      "notice": "This workspace has no Google account connection"}
        return result

    @app.post("/approvals/{call_id}/send")
    def send_draft(call_id: int, body: ExternalConfirmation, user_id=Depends(user)):
        with locks[user_id]:
            return perform(sessions, user_id, call_id, "gmail_send", body, clock, workspace)

    @app.get("/approvals/{call_id}/export")
    def export_email(call_id: int, user_id=Depends(user)):
        from app.agent.guard import check
        with sessions() as session:
            item = session.scalar(select(ToolCall).where(ToolCall.id == call_id, ToolCall.user_id == user_id,
                                                         ToolCall.tool == "draft_email"))
            if item is None:
                raise LookupError("Draft not found")
            if item.approval_status != "approved_not_sent":
                raise ValueError("Approve the draft before exporting it")
            guard = check("draft_email", item.arguments_json, ledger.active(session, user_id, clock.now()), clock.now())
            if not guard.allowed or guard.arguments != item.arguments_json:
                raise ConflictError("Current rules changed. Prepare and review the draft again")
            return {"filename": f"anchor-draft-{item.id}.eml", "content": email_file(item.arguments_json),
                    "mime": "message/rfc822", "sent": False}

    @app.get("/calendar")
    def calendar_items(user_id=Depends(user)):
        with sessions() as session:
            return [serialise(row) | {"review_hash": review_hash(calendar_payload(row))} for row in session.scalars(
                select(CalendarProposal).where(CalendarProposal.user_id == user_id).order_by(CalendarProposal.id.desc()))]

    @app.post("/calendar")
    def propose_calendar(body: CalendarRequest, user_id=Depends(user)):
        with locks[user_id], session_scope(sessions) as session:
            row = prepare_calendar(session, user_id, body, clock.now())
            return serialise(row) | {"review_hash": review_hash(calendar_payload(row))}

    @app.post("/calendar/{item_id}/publish")
    def publish_calendar(item_id: int, body: ExternalConfirmation, user_id=Depends(user)):
        with locks[user_id]:
            return perform(sessions, user_id, item_id, "calendar_publish", body, clock, workspace)

    @app.get("/calendar/{item_id}/export")
    def export_calendar(item_id: int, user_id=Depends(user)):
        with sessions() as session:
            item = session.scalar(select(CalendarProposal).where(CalendarProposal.id == item_id,
                                                                  CalendarProposal.user_id == user_id))
            if item is None:
                raise LookupError("Calendar proposal not found")
            return {"filename": f"anchor-event-{item.id}.ics", "content": calendar_file(item, clock.now()),
                    "mime": "text/calendar", "published": False}

    @app.get("/reminders")
    def reminders(user_id=Depends(user)):
        with sessions() as session:
            return [{key: value for key, value in serialise(x).items() if key != "notification_topic"}
                    for x in session.scalars(select(Reminder).where(Reminder.user_id == user_id))]

    @app.get("/tasks")
    def tasks(user_id=Depends(user)):
        with sessions() as session:
            return [serialise(x) for x in session.scalars(select(Task).where(Task.user_id == user_id)
                                                        .order_by(Task.id.desc()))]

    @app.patch("/tasks/{item_id}")
    def patch_task(item_id: int, body: TaskUpdate, user_id=Depends(user)):
        with locks[user_id], session_scope(sessions) as session:
            return serialise(update_task(session, user_id, item_id, body, clock.now()))

    @app.get("/audit")
    def audit(user_id=Depends(user)):
        with sessions() as session:
            rows = list(session.scalars(select(AuditEvent).where(AuditEvent.user_id == user_id)
                                        .order_by(AuditEvent.id)))
            return {"verification": audit_coverage(session, user_id), "events": [serialise(row) for row in rows]}

    @app.get("/observability")
    def observability(user_id=Depends(user)):
        from eval.metrics import latency, rate
        with sessions() as session:
            calls = list(session.scalars(select(ModelCall).where(ModelCall.user_id == user_id)))
            tools = list(session.scalars(select(ToolCall).where(ToolCall.user_id == user_id)))
            return {"model_requests": len(calls), "tool_requests": len(tools),
                    "model_latency_ms": latency([call.latency_ms for call in calls]),
                    "model_failure_rate": rate([not call.ok for call in calls]),
                    "input_tokens": sum(call.input_tokens for call in calls),
                    "output_tokens": sum(call.output_tokens for call in calls),
                    "model_versions": sorted({call.model for call in calls}),
                    "prompt_versions": sorted({call.prompt_version for call in calls}),
                    "incremental_model_api_fee_usd": 0,
                    "total_economic_cost_usd": None,
                    "cost_note": "Local inference has no metered API fee; electricity, equipment and internet are unmeasured",
                    "guard_blocked_tool_requests": sum(not call.guard_result.get("allowed", False) for call in tools)}

    @app.get("/notifications")
    def notifications(user_id=Depends(user)):
        with sessions() as session:
            return preferences(session, user_id)

    @app.post("/notifications")
    def notification_preferences(body: NotificationPreferences, user_id=Depends(user)):
        with locks[user_id], session_scope(sessions) as session:
            configure(session, user_id, body.enabled, body.accept_public_topic, clock.now())
            return preferences(session, user_id)

    @app.post("/notifications/test")
    def notification_test(body: NotificationTest, user_id=Depends(user)):
        with locks[user_id]:
            with sessions() as session:
                item = subscription(session, user_id)
                if item is None or not item.enabled:
                    raise ValueError("Enable browser reminder alerts before sending a setup test")
                topic = item.topic
            start = time.perf_counter()
            result = {}
            try:
                receipt = notifier.publish(topic, test=True)
                result = {"status": "accepted_by_service", "message_id": receipt.message_id,
                          "read_back_verified": notifier.read_back(topic, receipt, test=True),
                          "browser_display_confirmed": False}
                return result
            except NotificationUnavailable:
                result = {"status": "delivery_unconfirmed", "read_back_verified": False}
                raise
            finally:
                with session_scope(sessions) as session:
                    session.add(ToolCall(user_id=user_id, tool="notification_setup_test",
                        arguments_json={"payload_kind": "generic_test"}, guard_result={"allowed": True},
                        approval_status="explicit_test_request", result=result,
                        latency_ms=(time.perf_counter()-start)*1000, created_at=clock.now().isoformat()))

    @app.post("/compact")
    def compact(user_id=Depends(user)):
        with locks[user_id], session_scope(sessions) as session:
            row = compactor.compact(session, user_id, force=True)
            return serialise(row) if row else {"status": "More conversation is needed before compaction"}

    @app.get("/logs")
    def logs(user_id=Depends(user)):
        with sessions() as session:
            return {name: [serialise(x) for x in session.scalars(select(table).where(
                    table.user_id == user_id).order_by(table.id.desc()).limit(100))]
                    for name, table in [("model_calls", ModelCall), ("tool_calls", ToolCall),
                                        ("external_actions", ExternalAction)]}

    @app.post("/admin/clock", dependencies=[Depends(administrator)])
    def update_clock(body: ClockUpdate):
        clock.set(body.now)
        return {"now": clock.now().isoformat(), "demo": clock.override is not None}

    @app.get("/admin/results", dependencies=[Depends(administrator)])
    def results():
        return {str(p.relative_to(ROOT / "results")): json.loads(p.read_text(encoding="utf-8"))
                for p in (ROOT / "results").glob("*.json") if p.name not in {"environment.json", "model_downloads.json"}}

    return app

app = create_app()
