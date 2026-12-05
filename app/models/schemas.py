from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

Language = Literal["en", "ur", "ru"]
Scope = Literal["permanent", "until_revoked", "today", "tomorrow", "date", "date_range",
                "relative_days", "weekday", "conditional"]

class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Extraction(StrictModel):
    is_instruction: bool
    kind: Literal["prohibition", "obligation", "preference", "value"] | None = None
    action: str | None = None
    target: str | None = None
    value: str | None = None
    scope_type: Scope = "until_revoked"
    scope_phrase: str = ""
    condition_text: str | None = None
    replaces_ref: str | None = None
    is_revocation: bool = False

    @model_validator(mode="after")
    def complete_instruction(self):
        if self.is_instruction and not all((self.kind, self.action, self.target)):
            raise ValueError("Instructions require kind, action and target")
        if self.is_instruction and self.scope_type == "conditional" and not self.condition_text:
            raise ValueError("Conditional instructions require their original condition")
        return self

class ChatRequest(StrictModel):
    text: str = Field(min_length=1, max_length=16000)
    language: Language = "en"
    channel: Literal["web"] = "web"
    forwarded: bool = False

class InstructionDecision(StrictModel):
    decision: Literal["confirm", "cancel"]
    replace_id: int | None = None

class ApprovalDecision(StrictModel):
    decision: Literal["approve", "reject"]

class ClockUpdate(StrictModel):
    now: str | None

class NotificationPreferences(StrictModel):
    enabled: bool
    accept_public_topic: bool = False

    @model_validator(mode="after")
    def require_consent(self):
        if self.enabled and not self.accept_public_topic:
            raise ValueError("Please accept the public-topic notice before enabling external alerts")
        return self

class NotificationTest(StrictModel):
    send_generic_test: Literal[True]

class ReminderArgs(StrictModel):
    text: str = Field(min_length=1, max_length=4000)
    when_phrase: str = Field(min_length=1, max_length=200)

class TaskArgs(StrictModel):
    text: str = Field(min_length=1, max_length=4000)

class EmailArgs(StrictModel):
    to: list[str] = Field(min_length=1)
    cc: list[str] = Field(default_factory=list)
    subject: str = Field(min_length=1, max_length=300)
    body: str = Field(min_length=1, max_length=12000)

class AgentDecision(StrictModel):
    tool: Literal["set_reminder", "add_task", "draft_email", "reply"]
    arguments: dict = Field(default_factory=dict)
    reply: str = ""
