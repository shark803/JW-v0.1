# 持久化到 PostgreSQL（存储适配层）

平台通过**仓储适配层**（`backend/app/repositories`）访问存储，端点只依赖抽象接口。
默认 `STORAGE_BACKEND=memory`（进程内，重启即重置）；切到 PostgreSQL 只需改一个环境变量，
端点代码零改动。

## 架构

```
endpoints  ──▶  Repository 接口 (app/repositories/base.py)
                     ├── MemoryRepository      (memory.py)   内存
                     └── SqlRepository         (sql.py)      PostgreSQL / SQLAlchemy async
                              ▲
                     get_repositories() 按 settings.storage_backend 选择实现
```

- 表结构统一为「索引列 + JSON detail」（`app/models/store.py`）：实体完整内容存 `data` JSON 列，
  少量索引列用于 where 过滤。换库或加字段成本低。
- 种子数据是后端无关的单一来源：`app/db/seed.py`。

## 切换到 PostgreSQL（开发）

> 前提：本机 Docker daemon 已运行；当前用户不在 docker 组时命令需加 `sudo`。

```bash
# 1. 启动 PostgreSQL 容器（jw/jw/jw_fde @ :5432）
sudo docker compose -f deploy/postgres.dev.yml up -d

# 2. 建表（Alembic 迁移）
cd backend
export STORAGE_BACKEND=postgres
export DATABASE_URL=postgresql+asyncpg://jw:jw@localhost:5432/jw_fde
alembic upgrade head

# 3. 灌入种子数据（仅首次；持久化）
python -m app.db.seed

# 4. 以 postgres 后端启动服务
uvicorn app.main:app --reload
# 健康检查应显示 "storage":"postgres"
curl -s localhost:8000/health
```

把 `STORAGE_BACKEND` / `DATABASE_URL` 写入 `backend/.env` 即可持久生效（见 `.env.example`）。

## 验证持久化

```bash
# 新建一个项目，重启 uvicorn 后仍在 → 说明已落库
curl -s -X POST localhost:8000/api/v1/projects -H 'Content-Type: application/json' \
  -d '{"name":"persist-demo","key":"persist-demo","repoUrl":"git@git.local:x/persist-demo.git","defaultBranch":"main","owner":"t","enableMode":"gray"}'
# Ctrl-C 重启 uvicorn 后：
curl -s localhost:8000/api/v1/projects   # 仍包含 persist-demo
```

## 回到内存后端

```bash
unset STORAGE_BACKEND   # 或在 .env 中设为 memory
```
