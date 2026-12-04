"""Репозиторий пользователей."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.user import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_username(self, username: str) -> User | None:
        stmt = select(User).where(func.lower(User.username) == username.lower())
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get(self, user_id: UUID) -> User | None:
        return await self._session.get(User, user_id)

    async def count(self) -> int:
        stmt = select(func.count()).select_from(User)
        return (await self._session.execute(stmt)).scalar_one()

    async def create(
        self,
        *,
        username: str,
        password_hash: str,
        display_name: str | None,
        role: str,
    ) -> User:
        user = User(
            username=username,
            password_hash=password_hash,
            display_name=display_name,
            role=role,
        )
        self._session.add(user)
        await self._session.flush()
        await self._session.refresh(user)
        return user
