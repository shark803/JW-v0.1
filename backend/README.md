# Backend · FastAPI

JW FDE 平台后端。模块化 API，按 PRD 领域拆分。

## 运行

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # 配置 DATABASE_URL（PostgreSQL）

alembic revision --autogenerate -m "init schema"   # 首次生成迁移
alembic upgrade head                 # 建表
uvicorn app.main:app --reload
```

- API 文档：http://localhost:8000/docs
- 健康检查：http://localhost:8000/health

## 数据库

- PostgreSQL + 异步 SQLAlchemy 2.0（驱动 `asyncpg`）；迁移用同步驱动 `psycopg2`。
- 会话与 `Base` 在 `app/db/session.py`，ORM 模型在 `app/models/`。
- 迁移：`alembic revision --autogenerate -m "..."` → `alembic upgrade head`。
- 数据库不可用时，`/api/v1/projects` 降级返回样例数据（PRD §13.3）。

## 测试

```bash
pytest
```

## 目录

```
app/
  main.py            # 应用入口、CORS、路由挂载
  core/config.py     # 配置（环境变量 / .env，含 DATABASE_URL）
  api/v1/
    router.py        # 聚合各模块路由
    endpoints/       # projects/tasks/environments/sandbox/knowledge/skills/audit/stats
  schemas/           # Pydantic 契约（对应 PRD §12 数据模型）
  services/          # 业务逻辑（占位）
  models/            # SQLAlchemy ORM 模型
  db/session.py      # 异步引擎 + 会话 + get_db 依赖 + Base
alembic/             # 迁移环境与版本
tests/
```
