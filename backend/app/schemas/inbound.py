"""Schemas for Inbound Email Webhook API (Phase 10 Task P10-3).

Proves F1: Ingest raw inbound customer emails and immediately return execution references.
"""

import uuid
from datetime import datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator


class InboundEmailRequest(BaseModel):
    """Payload schema for POST /api/v1/inbound/email webhook (F1)."""

    model_config = ConfigDict(extra="ignore")

    message_id: str | None = Field(
        default=None,
        description="External client or mail server message ID",
    )
    sender: str = Field(
        ...,
        description="Sender email or formatted display name with email address",
    )
    recipient: str = Field(
        default="sales@techopscorp.com",
        description="Recipient email inbox address",
    )
    subject: str = Field(
        default="",
        description="Email subject line",
    )
    body_text: str = Field(
        ...,
        description="Plaintext email body content",
        validation_alias=AliasChoices("body_text", "body"),
    )
    received_at: datetime | str | None = Field(
        default=None,
        description="ISO timestamp when email was received",
    )

    @field_validator("sender")
    @classmethod
    def validate_sender(cls, v: str) -> str:
        clean = v.strip()
        if not clean or "@" not in clean:
            raise ValueError("Sender must contain a valid email address with '@'")
        return clean

    @field_validator("body_text")
    @classmethod
    def validate_body_text(cls, v: str) -> str:
        clean = v.strip()
        if not clean:
            raise ValueError("Email body cannot be empty")
        return clean


class InboundEmailResponse(BaseModel):
    """Schema for 202 Accepted response on email ingestion (F1)."""

    model_config = ConfigDict(from_attributes=True)

    session_id: uuid.UUID = Field(
        ...,
        description="Unique workflow execution session identifier",
    )
    status: str = Field(
        default="ACCEPTED",
        description="Initial lifecycle status",
    )
    telemetry_stream_url: str = Field(
        ...,
        description="URL for SSE real-time event streaming",
    )
    status_poll_url: str = Field(
        ...,
        description="URL for polling workflow status and audit trail",
    )
    trace_id: str = Field(
        ...,
        description="Distributed tracing identifier",
    )
