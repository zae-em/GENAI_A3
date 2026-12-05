from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.models.db import Base

class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(index=True)
    channel: Mapped[str] = mapped_column(default="web")
    role: Mapped[str]
    text: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(default="en")
    timestamp: Mapped[str]
    tokens: Mapped[int] = mapped_column(default=0)
    forwarded: Mapped[bool] = mapped_column(Boolean, default=False)

class Instruction(Base):
    __tablename__ = "instructions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(index=True)
    source_message_id: Mapped[int] = mapped_column(ForeignKey("messages.id"))
    source_text: Mapped[str] = mapped_column(Text)
    language: Mapped[str]
    kind: Mapped[str]
    action: Mapped[str]
    target: Mapped[str]
    value: Mapped[str | None]
    scope_type: Mapped[str]
    scope_phrase: Mapped[str]
    condition_text: Mapped[str | None]
    replaces_ref: Mapped[str | None]
    valid_from: Mapped[str]
    valid_until: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="pending")
    is_revocation: Mapped[bool] = mapped_column(Boolean, default=False)
    replaced_by_id: Mapped[int | None] = mapped_column(Integer)
    prompt_version: Mapped[str]
    created_at: Mapped[str]

class Summary(Base):
    __tablename__ = "summaries"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(index=True)
    covers_until_message_id: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    tokens: Mapped[int]
    budget: Mapped[int]
    cap_hit: Mapped[bool] = mapped_column(Boolean, default=False)
    prompt_version: Mapped[str]
    created_at: Mapped[str]

class ToolCall(Base):
    __tablename__ = "tool_calls"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(index=True)
    tool: Mapped[str]
    arguments_json: Mapped[dict] = mapped_column(JSON)
    guard_result: Mapped[dict] = mapped_column(JSON)
    approval_status: Mapped[str]
    result: Mapped[dict] = mapped_column(JSON)
    latency_ms: Mapped[float]
    created_at: Mapped[str]

class ModelCall(Base):
    __tablename__ = "model_calls"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(index=True)
    purpose: Mapped[str]
    model: Mapped[str]
    prompt_version: Mapped[str]
    configuration: Mapped[dict] = mapped_column(JSON)
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    latency_ms: Mapped[float]
    ok: Mapped[bool] = mapped_column(Boolean)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str]

class Reminder(Base):
    __tablename__ = "reminders"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(index=True)
    tool_call_id: Mapped[int] = mapped_column(ForeignKey("tool_calls.id"), unique=True)
    channel: Mapped[str]
    text: Mapped[str] = mapped_column(Text)
    due_at: Mapped[str]
    status: Mapped[str] = mapped_column(default="queued")
    delivered_at: Mapped[str | None]
    error: Mapped[str | None] = mapped_column(Text)
    notification_topic: Mapped[str | None]
    notification_status: Mapped[str] = mapped_column(default="not_requested", server_default="not_requested")
    notification_receipt: Mapped[str | None]
    notification_error: Mapped[str | None]

class NotificationSubscription(Base):
    __tablename__ = "notification_subscriptions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(unique=True, index=True)
    topic: Mapped[str] = mapped_column(unique=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_version: Mapped[str | None]
    created_at: Mapped[str]
    updated_at: Mapped[str]

class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(index=True)
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str]
