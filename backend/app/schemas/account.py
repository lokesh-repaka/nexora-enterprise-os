"""Pydantic v2 schemas for Account and Contact domain entities."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ContactRead(BaseModel):
    """Schema for individual contact representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    account_id: uuid.UUID | None = None
    email: str
    name: str
    role: str | None = None
    phone: str | None = None
    is_primary: bool = False
    created_at: datetime
    updated_at: datetime


class AccountSummary(BaseModel):
    """Schema for high-level account listing and search results."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    domain: str
    company_name: str
    industry: str | None = None
    headcount_range: str | None = None
    headquarters: str | None = None
    tier: str
    assigned_ae_id: str | None = None
    created_at: datetime
    updated_at: datetime


class AccountDetail(AccountSummary):
    """Schema for detailed account dossier with affiliated contacts."""

    account_dossier: dict[str, Any] = Field(default_factory=dict)
    contacts: list[ContactRead] = Field(default_factory=list)


class PaginatedAccountsResponse(BaseModel):
    """Paginated collection of enterprise accounts."""

    items: list[AccountSummary]
    total: int
    page: int
    size: int
    pages: int


class PaginatedContactsResponse(BaseModel):
    """Paginated collection of stakeholder contacts."""

    items: list[ContactRead]
    total: int
    page: int
    size: int
    pages: int
