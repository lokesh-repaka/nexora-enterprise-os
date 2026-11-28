"""Account and Contact repositories."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.models.account import Account, Contact
from backend.app.repositories.base import BaseRepository


class AccountRepository(BaseRepository[Account]):
    """Repository handling Account persistence and queries."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize AccountRepository."""
        super().__init__(session, Account)

    async def get_by_domain(self, domain: str) -> Account | None:
        """Fetch account by unique corporate email domain."""
        stmt = select(Account).where(Account.domain == domain.strip().lower())
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_with_contacts(self, account_id: uuid.UUID) -> Account | None:
        """Fetch account along with related contacts via eager loading."""
        stmt = (
            select(Account)
            .options(selectinload(Account.contacts))
            .where(Account.id == account_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_tier(
        self,
        tier: str,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[Account]:
        """List accounts classified under a specific ICP tier."""
        return await self.list(skip=skip, limit=limit, tier=tier)


class ContactRepository(BaseRepository[Contact]):
    """Repository handling Contact persistence and stakeholder queries."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize ContactRepository."""
        super().__init__(session, Contact)

    async def get_by_email(self, email: str) -> Contact | None:
        """Fetch contact by unique email address."""
        stmt = select(Contact).where(Contact.email == email.strip().lower())
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_account(self, account_id: uuid.UUID) -> Sequence[Contact]:
        """List all contacts affiliated with an account."""
        stmt = (
            select(Contact)
            .where(Contact.account_id == account_id)
            .order_by(Contact.is_primary.desc(), Contact.created_at)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_primary_for_account(self, account_id: uuid.UUID) -> Contact | None:
        """Fetch designated primary contact for an enterprise account."""
        stmt = select(Contact).where(
            Contact.account_id == account_id,
            Contact.is_primary.is_(True),
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
