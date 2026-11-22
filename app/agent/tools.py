import re
import time
from dataclasses import asdict

from sqlalchemy import select

from app.agent.guard import check
from app.channels.notifications import permitted_topic, subscription
from app.memory import ledger
from app.memory.scope import resolve_reminder
from app.models.schemas import EmailArgs, ReminderArgs, TaskArgs
from app.models.tables import Reminder, Task, ToolCall

TOOL_SCHEMAS = {"set_reminder": ReminderArgs, "add_task": TaskArgs, "draft_email": EmailArgs}
DESCRIPTIONS = {"set_reminder": "Schedule a reminder to the current user. Copy when_phrase verbatim; code computes time.",
                "add_task": "Store a new task for this user; task listing/completion are future work.",
                "draft_email": "Create an email draft for human approval. It will never be sent in Assignment 3."}

def definitions():
    return [{"type": "function", "function": {"name": name, "description": DESCRIPTIONS[name],
            "parameters": schema.model_json_schema()}} for name, schema in TOOL_SCHEMAS.items()]

def validate(tool, arguments):
    if tool not in TOOL_SCHEMAS:
        raise ValueError("Tool is not permitted")
    args = TOOL_SCHEMAS[tool].model_validate(arguments).model_dump()
    if tool == "draft_email":
        for address in args["to"] + args["cc"]:
            if not re.fullmatch(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+", address):
                raise ValueError("Please provide an explicit valid recipient email address")
    return args

def execute(session, user_id, channel, tool, arguments, clock):
    start = time.perf_counter()
    now = clock.now()
    args = validate(tool, arguments)
    due = resolve_reminder(args["when_phrase"], now) if tool == "set_reminder" else None
    guard = check(tool, args, ledger.active(session, user_id, now), now, due)
    status = "blocked" if not guard.allowed else "pending" if tool == "draft_email" else "not_required"
    call = ToolCall(user_id=user_id, tool=tool, arguments_json=guard.arguments, guard_result=asdict(guard),
        approval_status=status, result={}, latency_ms=0, created_at=now.isoformat())
    session.add(call)
    session.flush()
    if not guard.allowed:
        result = {"status": "blocked", "reasons": guard.reasons}
    elif tool == "draft_email":
        result = {"status": "awaiting_approval", "approval_id": call.id, "draft": guard.arguments,
                  "sent": False, "reasons": guard.reasons}
    elif tool == "set_reminder":
        destination = subscription(session, user_id)
        topic = destination.topic if destination and permitted_topic(session, user_id, destination.topic) else None
        row = Reminder(user_id=user_id, tool_call_id=call.id, channel=channel, text=args["text"],
                       due_at=due.isoformat(), status="queued", notification_topic=topic,
                       notification_status="pending" if topic else "not_requested")
        session.add(row)
        session.flush()
        result = {"status": "scheduled", "reminder_id": row.id, "due_at": due.isoformat(),
                  "external_notification": "ntfy" if topic else None}
    else:
        row = Task(user_id=user_id, text=args["text"], created_at=now.isoformat())
        session.add(row)
        session.flush()
        result = {"status": "stored", "task_id": row.id}
    call.result, call.latency_ms = result, (time.perf_counter()-start)*1000
    return call

def decide_approval(session, user_id, call_id, decision, clock):
    call = session.scalar(select(ToolCall).where(ToolCall.id == call_id, ToolCall.user_id == user_id))
    if call is None or call.tool != "draft_email":
        raise LookupError("Draft not found")
    if call.approval_status != "pending":
        raise ValueError("This draft has already been decided")
    if decision == "reject":
        call.approval_status, call.result = "rejected", {"status": "rejected", "sent": False}
        return call
    # Recheck at approval time: the rule state may have changed since the draft was created.
    guard = check(call.tool, call.arguments_json, ledger.active(session, user_id, clock.now()), clock.now())
    if not guard.allowed:
        call.guard_result = asdict(guard)
        raise ValueError("The draft conflicts with a current instruction; create a new draft")
    if guard.arguments != call.arguments_json:
        call.arguments_json, call.guard_result = guard.arguments, asdict(guard)
        call.result = {"status": "changed_since_review", "sent": False, "draft": guard.arguments}
        return call  # Changed draft must be reviewed again; it is never silently approved.
    call.approval_status = "approved_not_sent"
    call.result = {"status": "approved_not_sent", "sent": False, "draft": call.arguments_json}
    return call
