from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class ConversationCreate(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    order_number: str | None = Field(default=None, max_length=30)

    @field_validator("question")
    @classmethod
    def question_must_not_be_blank(cls, value: str) -> str:
        question = value.strip()
        if not question:
            raise ValueError("Question must not be blank.")
        return question

    @field_validator("order_number")
    @classmethod
    def normalize_order_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        order_number = value.strip()
        return order_number or None


class ConversationReply(BaseModel):
    message: str = Field(min_length=1, max_length=4000)

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        message = value.strip()
        if not message:
            raise ValueError("Message must not be blank.")
        return message


class ConversationResponse(BaseModel):
    conversation_id: UUID
    status: Literal["awaiting_input", "completed"]
    reply: str
    required_input: Literal["order_number", "ticket_approval"] | None = None
    intent: str | None = None
    requires_human_intervention: bool = False
    ticket_number: str | None = None
