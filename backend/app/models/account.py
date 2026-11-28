"""Account and Contact domain models."""

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, ForeignKey, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from backend.app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from backend.app.models.workflow import InboundInquiry

JSON_TYPE = JSON().with_variant(JSONB, "postgresql")


class Account(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Enterprise prospect or customer account (long-term relationship memory)."""

    __tablename__ = "accounts"

    domain: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    company_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    industry: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    headcount_range: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    headquarters: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    tier: Mapped[str] = mapped_column(
        String(50),
        default="TIER_3_SELFSERVE",
        nullable=False,
    )
    assigned_ae_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    account_dossier: Mapped[dict[str, Any]] = mapped_column(
        JSON_TYPE,
        default=dict,
        nullable=False,
    )

    # Relationships
    contacts: Mapped[list["Contact"]] = relationship(
        back_populates="account",
        cascade="all, delete-orphan",
        order_by="Contact.created_at",
    )
    inquiries: Mapped[list["InboundInquiry"]] = relationship(
        back_populates="account",
        order_by="InboundInquiry.created_at.desc()",
    )


class Contact(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Individual contact associated with an enterprise account."""

    __tablename__ = "contacts"

    account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    role: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    phone: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    is_primary: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    # Relationship
    account: Mapped[Account | None] = relationship(
        back_populates="contacts",
    )
