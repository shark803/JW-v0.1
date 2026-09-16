"""内存实现：进程内字典存储。重启即丢失，适合无 DB 的本地联调。"""

from __future__ import annotations

from typing import Generic

from app.repositories.base import Repository, S, SingletonRepository, T


def _field_value(obj: object, field: str) -> object:
    value = getattr(obj, field, None)
    return getattr(value, "value", value)  # 枚举取 .value


def _matches(obj: object, where: dict[str, object]) -> bool:
    for key, expected in where.items():
        if expected is None:
            continue
        if _field_value(obj, key) != expected:
            return False
    return True


class MemoryRepository(Repository[T], Generic[T]):
    def __init__(self, items: list[T] | None = None) -> None:
        self._store: dict[str, T] = {}
        for item in items or []:
            self._store[item.id] = item

    async def list(self, **where: object) -> list[T]:
        return [o.model_copy(deep=True) for o in self._store.values() if _matches(o, where)]

    async def get(self, id: str) -> T | None:
        obj = self._store.get(id)
        return obj.model_copy(deep=True) if obj else None

    async def add(self, obj: T) -> T:
        self._store[obj.id] = obj.model_copy(deep=True)
        return obj

    async def update(self, obj: T) -> T:
        self._store[obj.id] = obj.model_copy(deep=True)
        return obj

    async def delete(self, id: str) -> None:
        self._store.pop(id, None)


class MemorySingletonRepository(SingletonRepository[S], Generic[S]):
    def __init__(self, value: S) -> None:
        self._value = value.model_copy(deep=True)

    async def get(self) -> S:
        return self._value.model_copy(deep=True)

    async def set(self, obj: S) -> S:
        self._value = obj.model_copy(deep=True)
        return obj
