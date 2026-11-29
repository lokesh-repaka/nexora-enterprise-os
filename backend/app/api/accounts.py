"""Account and Contact browse endpoints (Phase 4 Task P4-2)."""

import math
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.db import get_async_session
from backend.app.core.security import TokenPayload, require_viewer
from backend.app.repositories.account import AccountRepository, ContactRepository
from backend.app.schemas.account import (
    AccountDetail,
    AccountSummary,
    ContactRead,
    PaginatedAccountsResponse,
    PaginatedContactsResponse,
)

router = APIRouter(tags=["Accounts & Contacts"])


@router.get("/accounts", response_model=PaginatedAccountsResponse)
async def list_accounts(
    session: Annotated[AsyncSession, Depends(get_async_session)],
    _: Annotated[TokenPayload, Depends(require_viewer)],
    page: Annotated[int, Query(ge=1, description="Page number starting at 1")] = 1,
    size: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
    tier: Annotated[str | None, Query(description="Filter by ICP tier")] = None,
    industry: Annotated[str | None, Query(description="Filter by industry")] = None,
    search: Annotated[
        str | None, Query(description="Keyword search on domain or company name")
    ] = None,
) -> PaginatedAccountsResponse:
    """Browse enterprise accounts with pagination, tier filters, and keyword search."""
    skip = (page - 1) * size
    repo = AccountRepository(session)
    accounts, total = await repo.search(
        query=search,
        tier=tier,
        industry=industry,
        skip=skip,
        limit=size,
    )
    pages = max(1, math.ceil(total / size)) if total > 0 else 1

    return PaginatedAccountsResponse(
        items=[AccountSummary.model_validate(a) for a in accounts],
        total=total,
        page=page,
        size=size,
        pages=pages,
    )


@router.get("/accounts/{account_id}", response_model=AccountDetail)
async def get_account(
    account_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    _: Annotated[TokenPayload, Depends(require_viewer)],
) -> AccountDetail:
    """Retrieve complete account dossier including affiliated contacts."""
    repo = AccountRepository(session)
    account = await repo.get_with_contacts(account_id)
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Account with ID '{account_id}' not found",
        )
    return AccountDetail.model_validate(account)


@router.get("/accounts/{account_id}/contacts", response_model=list[ContactRead])
async def get_account_contacts(
    account_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    _: Annotated[TokenPayload, Depends(require_viewer)],
) -> list[ContactRead]:
    """Retrieve all contacts associated with a specific enterprise account."""
    account_repo = AccountRepository(session)
    account = await account_repo.get(account_id)
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Account with ID '{account_id}' not found",
        )

    contact_repo = ContactRepository(session)
    contacts = await contact_repo.list_by_account(account_id)
    return [ContactRead.model_validate(c) for c in contacts]


@router.get("/contacts", response_model=PaginatedContactsResponse)
async def list_contacts(
    session: Annotated[AsyncSession, Depends(get_async_session)],
    _: Annotated[TokenPayload, Depends(require_viewer)],
    page: Annotated[int, Query(ge=1, description="Page number")] = 1,
    size: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
    account_id: Annotated[
        uuid.UUID | None, Query(description="Filter by account ID")
    ] = None,
    search: Annotated[
        str | None, Query(description="Search contact name or email")
    ] = None,
) -> PaginatedContactsResponse:
    """Browse stakeholder contacts across accounts with search and pagination."""
    skip = (page - 1) * size
    repo = ContactRepository(session)
    contacts, total = await repo.search(
        query=search,
        account_id=account_id,
        skip=skip,
        limit=size,
    )
    pages = max(1, math.ceil(total / size)) if total > 0 else 1

    return PaginatedContactsResponse(
        items=[ContactRead.model_validate(c) for c in contacts],
        total=total,
        page=page,
        size=size,
        pages=pages,
    )


@router.get("/contacts/{contact_id}", response_model=ContactRead)
async def get_contact(
    contact_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    _: Annotated[TokenPayload, Depends(require_viewer)],
) -> ContactRead:
    """Retrieve details of a single contact."""
    repo = ContactRepository(session)
    contact = await repo.get(contact_id)
    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Contact with ID '{contact_id}' not found",
        )
    return ContactRead.model_validate(contact)
