"""Generic BaseRepository providing asynchronous CRUD operations for SQLAlchemy 2.0 models."""

from collections.abc import Sequence
from typing import Any, Generic, TypeVar

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.base import Base

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    """Generic async repository encapsulating session operations for ModelT."""

    def __init__(self, session: AsyncSession, model_cls: type[ModelT]) -> None:
        """Initialize repository with active async session and target model class."""
        self.session = session
        self.model_cls = model_cls

    async def get(self, id_: Any) -> ModelT | None:
        """Fetch a single record by primary key."""
        return await self.session.get(self.model_cls, id_)

    async def list(
        self,
        skip: int = 0,
        limit: int = 100,
        **filters: Any,
    ) -> Sequence[ModelT]:
        """List records with optional pagination and equality filters."""
        stmt = select(self.model_cls)
        for field, value in filters.items():
            if hasattr(self.model_cls, field) and value is not None:
                stmt = stmt.where(getattr(self.model_cls, field) == value)
        stmt = stmt.offset(skip).limit(limit)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def count(self, **filters: Any) -> int:
        """Count total records matching optional equality filters."""
        stmt = select(func.count()).select_from(self.model_cls)
        for field, value in filters.items():
            if hasattr(self.model_cls, field) and value is not None:
                stmt = stmt.where(getattr(self.model_cls, field) == value)
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def create(self, entity: ModelT) -> ModelT:
        """Persist a new model entity and commit the transaction."""
        self.session.add(entity)
        await self.session.commit()
        await self.session.refresh(entity)
        return entity

    async def update(self, id_: Any, **values: Any) -> ModelT | None:
        """Update fields on an existing record and commit."""
        entity = await self.get(id_)
        if entity is None:
            return None
        for field, value in values.items():
            if hasattr(entity, field):
                setattr(entity, field, value)
        await self.session.commit()
        await self.session.refresh(entity)
        return entity

    async def delete(self, id_: Any) -> bool:
        """Delete a record by primary key and commit."""
        entity = await self.get(id_)
        if entity is None:
            return False
        await self.session.delete(entity)
        await self.session.commit()
        return True
