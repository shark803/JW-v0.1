"""仓储抽象层接口。

端点只依赖这里的抽象；具体存储（内存 / PostgreSQL）由实现提供，
通过 app.repositories.get_repositories() 按 settings.storage_backend 选择。
切换存储后端不需要改动端点（见 [[storage-abstraction-preference]]）。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)
S = TypeVar("S", bound=BaseModel)


class Repository(ABC, Generic[T]):
    """按 id 主键的实体仓储。list 支持精确匹配过滤（仅作用于索引列）。"""

    @abstractmethod
    async def list(self, **where: object) -> list[T]: ...

    @abstractmethod
    async def get(self, id: str) -> T | None: ...

    @abstractmethod
    async def add(self, obj: T) -> T: ...

    @abstractmethod
    async def update(self, obj: T) -> T: ...

    @abstractmethod
    async def delete(self, id: str) -> None: ...


class SingletonRepository(ABC, Generic[S]):
    """单例配置仓储（如系统设置）。"""

    @abstractmethod
    async def get(self) -> S: ...

    @abstractmethod
    async def set(self, obj: S) -> S: ...
