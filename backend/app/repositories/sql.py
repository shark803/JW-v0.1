"""PostgreSQL 实现：SQLAlchemy async，表结构为「索引列 + JSON detail」。

实体完整内容存入 data JSON 列；少量索引列用于 where 过滤。
读时 model_validate(row.data) 还原 Pydantic；写时 model_dump(mode="json") 落库。
"""

from __future__ import annotations

from typing import Generic

from sqlalchemy import delete as sql_delete
from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.repositories.base import Repository, S, SingletonRepository, T


def _col_value(obj: object, col: str) -> object:
    value = getattr(obj, col)
    return getattr(value, "value", value)  # 枚举取 .value


class SqlRepository(Repository[T], Generic[T]):
    def __init__(self, orm_cls: type, model_cls: type[T], index_cols: list[str]) -> None:
        self._orm = orm_cls
        self._model = model_cls
        self._index = index_cols

    async def list(self, **where: object) -> list[T]:
        async with AsyncSessionLocal() as session:
            stmt = select(self._orm)
            for key, value in where.items():
                if value is None:
                    continue
                stmt = stmt.where(getattr(self._orm, key) == value)
            rows = (await session.execute(stmt)).scalars().all()
            return [self._model.model_validate(row.data) for row in rows]

    async def get(self, id: str) -> T | None:
        async with AsyncSessionLocal() as session:
            row = await session.get(self._orm, id)
            return self._model.model_validate(row.data) if row else None

    async def add(self, obj: T) -> T:
        async with AsyncSessionLocal() as session:
            row = self._orm(
                id=obj.id,
                data=obj.model_dump(mode="json"),
                **{c: _col_value(obj, c) for c in self._index},
            )
            session.add(row)
            await session.commit()
            return obj

    async def update(self, obj: T) -> T:
        async with AsyncSessionLocal() as session:
            row = await session.get(self._orm, obj.id)
            if row is None:
                row = self._orm(id=obj.id)
                session.add(row)
            row.data = obj.model_dump(mode="json")
            for col in self._index:
                setattr(row, col, _col_value(obj, col))
            await session.commit()
            return obj

    async def delete(self, id: str) -> None:
        async with AsyncSessionLocal() as session:
            await session.execute(sql_delete(self._orm).where(self._orm.id == id))
            await session.commit()


class SqlSingletonRepository(SingletonRepository[S], Generic[S]):
    def __init__(self, orm_cls: type, model_cls: type[S], row_id: str = "default") -> None:
        self._orm = orm_cls
        self._model = model_cls
        self._id = row_id

    async def get(self) -> S:
        async with AsyncSessionLocal() as session:
            row = await session.get(self._orm, self._id)
            return self._model.model_validate(row.data) if row else self._model()

    async def set(self, obj: S) -> S:
        async with AsyncSessionLocal() as session:
            row = await session.get(self._orm, self._id)
            if row is None:
                row = self._orm(id=self._id)
                session.add(row)
            row.data = obj.model_dump(mode="json")
            await session.commit()
            return obj
