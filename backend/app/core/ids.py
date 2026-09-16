"""统一实体 ID 生成：毫秒时间戳 + 随机后缀，避免同秒/并发创建主键冲突。

历史上多处用 `f"{prefix}_{int(now.timestamp())}"`（秒级），并发或同秒创建会撞主键，
在 PostgreSQL 上 INSERT 冲突 → 500（表现为“提交/创建失败”）。统一走本助手。
"""

from __future__ import annotations

import secrets
from datetime import datetime, timezone


def new_id(prefix: str) -> str:
    """返回形如 `{prefix}_{毫秒}{6位随机}` 的唯一 ID。"""
    now = datetime.now(timezone.utc)
    return f"{prefix}_{int(now.timestamp() * 1000)}{secrets.token_hex(3)}"
