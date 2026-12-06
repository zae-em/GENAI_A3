from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)
    text: str | None = Field(default=None, min_length=1, max_length=4000)
    status: Literal["todo", "done", "deleted"] | None = None

    @model_validator(mode="after")
    def meaningful_edit(self):
        if self.text is None and self.status is None:
            raise ValueError("Choose a task change")
        if self.text is not None and not self.text.strip():
            raise ValueError("Task text cannot be blank")
        return self


class InstructionEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=16000)
    language: Literal["en", "ur", "ru"] = "en"
    expected_version: int = Field(ge=1)


class ExternalConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm_external_action: Literal[True]
    review_hash: str = Field(pattern=r"^[a-f0-9]{64}$")


class CalendarRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(min_length=1, max_length=300)
    description: str = Field(default="", max_length=12000)
    start_at: str = Field(max_length=80)
    end_at: str = Field(max_length=80)
