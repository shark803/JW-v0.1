# JW · 企业内网 AI Coding / FDE 平台

> 以**项目为中心**的企业内网 AI Coding 管理与协作平台。管理员通过向导式配置即可为项目启用代码问答、代码生成、Bug 修复、单测生成、Diff/PR 生成等能力；开发者在 Web / IDE / CLI 中使用统一的 AI Coding 能力；Agent 在受控的轻量沙箱中执行，只产出 Diff / Patch / PR，不直接写入保护分支。
>
> 版本：**V0.1**　·　依据 PRD：`AI_Coding_Platform_PRD_V0.2.docx`

本平台**不**部署/训练大模型、不建设模型网关、不在线下载依赖、不替代 CI/CD、不自动合并代码。模型推理由既有的模型网关产品提供，本平台只负责**项目级启用、代码上下文、文档知识库联动、Skill 导入适配、离线构建环境绑定、轻量沙箱执行、任务协作与审计治理**。

---

## 技术栈

| 层 | 选型 | 说明 |
| --- | --- | --- |
| 前端 | **Vue 3 + Vite + TypeScript** | SPA，极简风格 + 浅色色调，与后端通过 REST 解耦 |
| UI 组件库 | **Element Plus** | 主色对齐品牌蓝 `#2563eb`，浅色主题 |
| 状态管理 | Pinia | |
| 路由 | Vue Router | |
| HTTP | Axios | 统一封装于 `frontend/src/api` |
| 后端 | **Python 3.10+ / FastAPI** | 模块化 API，OpenAPI 文档自动生成 |
| 数据校验 | Pydantic v2 | |
| 数据库 | **PostgreSQL 16** | 异步 SQLAlchemy 2.0 (asyncpg) + Alembic 迁移 |
| 部署 | Docker / docker-compose | 见 `deploy/`（含 Postgres 服务） |
| CI/CD | GitHub Actions | 见 `.github/workflows/ci.yml` |

---

## 目录结构

```
JW-v0.1/
├── frontend/                 # Vue 3 + Vite + TS 前端（SPA）
│   ├── public/
│   ├── src/
│   │   ├── api/              # 后端接口封装（按模块拆分）
│   │   ├── router/           # 路由（按一级导航组织）
│   │   ├── stores/           # Pinia 状态
│   │   ├── layouts/          # 主框架布局
│   │   ├── components/       # 通用组件
│   │   ├── composables/      # 组合式函数
│   │   ├── styles/           # 主题 token（浅色极简）
│   │   ├── types/            # 全局类型
│   │   ├── utils/
│   │   └── views/            # 页面，对应 PRD 一级导航
│   │       ├── home/         # 首页工作台
│   │       ├── projects/     # 项目管理 + 新建向导
│   │       ├── tasks/        # AI / Agent 任务中心
│   │       ├── workbench/    # 开发者工作台
│   │       ├── environments/ # 离线构建环境包中心
│   │       ├── sandbox/      # 轻量沙箱策略
│   │       ├── knowledge/    # 文档知识库联动
│   │       ├── skills/       # Skill 导入/选择/适配
│   │       ├── audit/        # 审计与风控
│   │       ├── stats/        # 统计分析
│   │       └── settings/     # 系统设置
│   ├── index.html
│   ├── vite.config.ts
│   ├── tsconfig.json
│   └── package.json
│
├── backend/                  # FastAPI 后端
│   ├── app/
│   │   ├── main.py           # 应用入口
│   │   ├── core/             # 配置、安全、日志
│   │   ├── api/v1/           # 路由 + endpoints（按领域拆分）
│   │   ├── schemas/          # Pydantic 模型
│   │   ├── services/         # 业务逻辑
│   │   ├── models/           # SQLAlchemy ORM 模型
│   │   └── db/               # 异步会话 + 声明式 Base
│   ├── alembic/              # 数据库迁移
│   ├── tests/
│   ├── pyproject.toml
│   └── requirements.txt
│
├── docs/                     # 架构 / 模块映射文档
├── deploy/                   # Dockerfile + docker-compose
├── .github/workflows/        # CI/CD
├── package.json              # 根：workspace 脚本
└── README.md
```

---

## 快速开始

### 环境要求
- Node.js ≥ 18.18，npm ≥ 9
- Python ≥ 3.10
- PostgreSQL ≥ 14（本地或 `deploy/docker-compose.yml` 提供）

### 1. 前端

```bash
# 在仓库根目录（workspace）安装前端依赖
npm install

# 启动前端开发服务器（默认 http://localhost:5173）
npm run dev
```

### 2. 后端

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env          # 按需修改 DATABASE_URL
alembic revision --autogenerate -m "init schema"   # 首次：生成迁移
alembic upgrade head          # 建表

# 启动后端（默认 http://localhost:8000，文档 /docs）
uvicorn app.main:app --reload
```

> 数据库未就绪时，项目列表接口会返回内存样例数据（PRD §13.3 可用性降级），便于前端先行联调。

> 也可在根目录使用快捷脚本：`npm run backend:install`、`npm run backend:dev`、`npm run backend:test`。

前端开发服务器已通过 Vite 代理把 `/api` 转发到 `http://localhost:8000`（见 `frontend/vite.config.ts`），无需额外配置跨域。

### 3. 容器化运行（可选）

```bash
cd deploy
docker compose up --build
```

---

## 功能模块（对应 PRD）

| 模块 | MVP 范围 |
| --- | --- |
| 项目管理 | 项目创建、Git 仓库接入、权限同步、灰度配置、七步新建向导 |
| 代码索引 | 索引范围配置、首次/增量索引、权限过滤 |
| AI 功能 | 代码问答、Bug 修复 Agent、单测生成 Agent |
| 环境包 | 注册、manifest 校验、项目绑定 |
| 轻量沙箱 | 临时 workspace、容器沙箱、命令白名单、网络策略、资源限制 |
| 任务协作 | Agent 计划/确认、执行日志、Diff、下载 patch、创建 PR/MR |
| 审计统计 | 基础审计日志、风险事件、项目使用统计 |
| 文档知识库 | 绑定既有集合、权限模式、文档检索引用、上下文联动 |
| Skills | 内置最佳实践、Skill 导入、项目选择与适配、灰度启用 |

---

## 设计约束（务必遵循）

- **权限继承**：AI 可访问代码范围不得超过用户在代码仓库中的实际权限；上下文返回模型前必须完成权限过滤。
- **离线可用**：沙箱默认禁止公网，依赖必须来自环境包 / 内网制品库 / 离线缓存。
- **人工确认**：Agent 修改代码、执行高风险命令、创建 PR 前必须按项目策略确认。
- **可追踪**：AI 上下文、Diff、命令、测试结果均须可审计；日志默认脱敏，不记录代码全文。
- **保护分支只读**：AI 输出只能以 Diff / Patch / 临时分支 / PR/MR 形式交付。

---

## 约定

- 前端页面目录与 PRD「一级导航」一一对应，便于按模块协作。
- 后端 endpoints 按领域（projects / tasks / environments / sandbox / knowledge / skills / audit / stats）拆分。
- 接口契约见后端 `/docs`（Swagger）与 `/redoc`。

详见 [`docs/architecture.md`](docs/architecture.md)。
