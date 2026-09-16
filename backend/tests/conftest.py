"""测试环境固化：在导入应用前关闭强制鉴权。

本地开发 `.env` 会置 `AUTH_REQUIRED=true`（全站强制登录），
但单元测试走的是「无令牌按默认用户放行」的开发回退路径（CLAUDE.md §用户登录与角色）。
在此把环境变量显式置 false —— 真实环境变量优先级高于 .env，保证测试不受本机 .env 影响。
"""

import os

os.environ.setdefault("AUTH_REQUIRED", "false")
os.environ["AUTH_REQUIRED"] = "false"
# 测试用内存后端：确定性样例种子（proj_001 payment-service…），不碰开发者的 Postgres
os.environ["STORAGE_BACKEND"] = "memory"

import asyncio

import pytest


@pytest.fixture(scope="session", autouse=True)
def _seed_memory_repositories() -> None:
    """注入内存样例数据。

    应用平时靠 startup 事件播种，但测试里 `TestClient(app)` 是模块级构造、
    不触发 lifespan/startup，故在此显式播种全局仓储单例（与应用用的是同一实例）。
    仅 test_health 依赖该单例；其余测试各自构造隔离的 Repositories，不受影响。
    """
    from app.db.seed import seed_repositories
    from app.repositories import get_repositories

    asyncio.run(seed_repositories(get_repositories()))
