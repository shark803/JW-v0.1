# CLAUDE.md

本文件为 Claude Code 在本仓库工作时的规范约束。**写代码前先读这里，并严格遵守。**

JW · 企业内网 AI Coding / FDE 平台 —— 以项目为中心的 AI Coding 管理与协作平台。
产品需求见 `AI_Coding_Platform_PRD_V0.2.docx`，架构索引见 `docs/architecture.md`。

---

## 1. 技术选型

| 层 | 选型 |
| --- | --- |
| 前端 | Vue 3 (`<script setup>` + Composition API) + Vite + TypeScript |
| UI 组件库 | Element Plus（浅色主题，主色 `#2563eb`） |
| 状态管理 | Pinia |
| 路由 | Vue Router（history 模式） |
| HTTP | Axios（统一封装于 `frontend/src/api`） |
| 后端 | Python 3.10+ / FastAPI |
| 数据校验 | Pydantic v2 |
| ORM / DB | SQLAlchemy 2.0（async, asyncpg）+ PostgreSQL 16 |
| 迁移 | Alembic |
| 部署 | Docker / docker-compose |

**整体风格：前后端分离、极简、浅色色调。** 前端为纯 SPA，经 Vite `/api` 代理调用独立的 FastAPI 后端。

---

## 2. 项目架构

单仓双目录：`frontend/` + `backend/`。

```
JW-v0.1/
├── frontend/                 # Vue 3 SPA
│   └── src/
│       ├── api/              # 后端接口封装，一个领域一个文件（client.ts 为 axios 实例）
│       ├── router/           # 路由，按一级导航组织，懒加载
│       ├── stores/           # Pinia store
│       ├── layouts/          # MainLayout（侧栏 + 顶栏）
│       ├── components/       # 通用组件（common/ 放跨页面复用）
│       ├── composables/      # 组合式函数 useXxx
│       ├── styles/           # theme.css（设计 token）+ element-overrides.css
│       ├── types/            # 全局 TS 类型（对应后端 schema）
│       ├── utils/
│       └── views/            # 页面，每个一级导航一个目录
│
├── backend/                  # FastAPI
│   ├── app/
│   │   ├── main.py           # 应用入口、CORS、路由挂载、/health
│   │   ├── core/config.py    # Settings（环境变量 / .env）
│   │   ├── api/v1/
│   │   │   ├── router.py     # 聚合各模块路由
│   │   │   └── endpoints/    # 按领域拆分的路由处理
│   │   ├── schemas/          # Pydantic 契约（请求/响应模型）
│   │   ├── repositories/     # 存储适配层：base 接口 + memory + sql 实现 + 工厂
│   │   ├── services/         # 业务逻辑（endpoint 只做编排，逻辑下沉到这里）
│   │   ├── models/store.py   # SQLAlchemy ORM 表（索引列 + JSON detail）
│   │   └── db/               # session（引擎/会话/Base）+ seed（后端无关种子）
│   ├── alembic/              # 数据库迁移
│   └── tests/
│
├── docs/                     # 架构与模块映射
├── deploy/                   # Dockerfile + docker-compose + nginx
└── .github/workflows/        # CI
```

### 分层职责（后端）
- **endpoints**：仅负责路由、参数校验、依赖注入、调用 service；不写业务逻辑。
- **services**：业务逻辑、事务编排；接收/返回 schema 或领域对象。
- **models**：ORM 表结构；不含业务逻辑。
- **schemas**：对外契约，与 ORM 解耦。

### 存储适配层（重要）
- 端点**只依赖 `app/repositories` 抽象接口**，通过 `get_repositories()` 取仓储；不直接写 SQL/session。
- 后端由 `STORAGE_BACKEND=memory|postgres` 切换（见 `deploy/POSTGRES.md`），端点零改动。
- ORM 表统一「索引列 + JSON detail」（`app/models/store.py`）；改实体字段通常只动 Pydantic schema，表结构不变。
- 样例数据唯一来源 `app/db/seed.py`：memory 启动自动注入；postgres 用 `python -m app.db.seed` 灌一次。
- 仅当新增/调整索引列时，才需要新建 Alembic 迁移。

### 集成与治理（OpenCode / CLI 联动）
- **单一治理平面**：Web、OpenCode(MCP)、CLI 都经同一套**服务层**（`app/services/`：鉴权→项目策略绑定→写审计→执行）。新增受治理动作请放进 service，端点只编排。
- **鉴权**：PAT 个人访问令牌，`app/core/security.py` 的 `current_principal` 依赖解析 `Authorization: Bearer {id}.{secret}`。开关 `AUTH_REQUIRED`（默认 False，无令牌按默认用户放行以不破坏 Web；提供了无效令牌一律 401）。令牌经 `app/api/v1/endpoints/tokens.py` 签发，库存 sha256，明文仅创建时返回一次。
- **来源渠道**：客户端带 `X-JW-Source: web|opencode|cli`，审计事件记 `source`（`AuditEvent.source`）；写审计统一用 `app/services/audit_service.record(...)`。
- **项目即策略**：`Project.environment_id/sandbox_policy_id` 是建任务时绑定的沙箱/环境来源；`task_service.create_task` 据此 stamp 任务，保证 Web/OpenCode/CLI 同一项目同一策略。
- **MCP 适配器** `mcp_server/`（独立 stdio 程序，依赖见其 `requirements.txt`）：纯 REST 客户端，不含业务逻辑。**CLI** `cli/`（`aic`，Typer，独立包）。两者都带 PAT + X-JW-Source。
- 注意：`mcp` 依赖会拉高 starlette；后端 `requirements.txt` 已 `starlette>=0.40,<0.42` 兼容 fastapi 0.115.4（stdio 不需要 SSE）。

### 用户登录与角色
- **本地用户名/密码**（PRD §3.1 六角色）：`users` 表，PBKDF2 哈希（`security.hash_password/verify_password`）。`app/api/v1/endpoints/auth.py`：`login`(签发会话令牌，复用 AccessToken 存储) / `me` / `logout`(吊销)。
- **全站强制鉴权**：`AUTH_REQUIRED=true`；`router.py` 给除 `auth` 外所有子路由挂 `Depends(current_principal)`。会话令牌与 PAT 是同一种 Bearer，CLI/MCP 照常。
- **前端**：`stores/auth.ts`（令牌存 localStorage）、`api/client.ts` 注入 Bearer + 401 跳登录、`router` 守卫强制登录、`MainLayout` 按 `user.role` 过滤侧栏（§5.2）。演示账号 admin/admin123 等（密码=用户名+123）。
- 改鉴权相关务必同时考虑 `auth_required=False` 的开发回退路径不被破坏。

### 代码平台（GitLab）真实接入
- **令牌加密存储**：`CodePlatformConnector.token` 存 `enc::` 前缀密文（`security.encrypt_secret/decrypt_secret`，Fernet 密钥由 `secret_key` 派生）。`GET /settings` 脱敏（token 置空，仅 `token_configured` 表示已配置）；`PUT` 留空保持原令牌、有值则加密。
- **真实调用**：`app/services/gitlab_service.py`（用解密令牌调 GitLab API）：`test_connection` / `list_branches` / `create_merge_request`。端点：`POST /settings/code-platform/test`、`GET /projects/{id}/branches`；`task_service.create_pr` 若项目 repo 在已配置的 GitLab 则真实建 MR（失败回退占位，不阻断）。
- **本地 GitLab**：`deploy/gitlab.dev.yml` + 一组脚本（bootstrap 铸 root PAT、setup 建仓推码、harden 建 group/服务账号/受限 CI 令牌、link/verify）。令牌文件 `/tmp/jw_gitlab_token`（root）、`/tmp/jw_gitlab_ci_token`（受限 CI）。起容器需 sudo（用户不在 docker 组）。

### 大模型网关真实接入
- **密钥加密存储**：`ModelGatewayRef.api_key` 存 `enc::` 密文（复用 `security.encrypt_secret`）；GET 脱敏（`api_key` 置空，仅 `key_configured`）；PUT 留空保持、有值加密。`protocol` = `openai`(/v1/chat/completions, Bearer) | `anthropic`(/v1/messages, x-api-key)。
- **真实调用**：`app/services/gateway_service.py` 的 `chat()` / `test_connection()`；端点 `POST /settings/model-gateway/test`。
- **代码问答已接真模型**：`workbench_service.ask` 配了网关则真实调用（answer 为模型输出，真实模式下不再附演示引用），未配置/失败回退演示文本。task 的执行计划生成、知识库 embedding 检索仍是占位（后续）。
- 秘钥/令牌脱敏统一在 `settings.py` 的 `_redacted` + `_merge_secret`。

### 领域划分（前后端一一对应，见 `docs/architecture.md`）
`projects` · `tasks`(Agent 任务) · `environments`(环境包) · `sandbox` · `knowledge`(知识库) · `skills` · `audit` · `stats`

---

## 3. 命名规范

### 通用
- 所有标识符语义化、可读；缩写仅用公认的（id, url, api, db, repo）。
- 文件末尾保留换行；缩进见 `.editorconfig`（TS/Vue 2 空格，Python 4 空格）。

### 前端（TypeScript / Vue）
| 对象 | 约定 | 示例 |
| --- | --- | --- |
| 变量 / 函数 / 方法 | **camelCase** | `projectList`, `fetchProjects()` |
| 组件名 / 类 / 类型 / 接口 / 枚举 | **PascalCase** | `ProjectListView`, `interface Project`, `type AgentTaskStatus` |
| 组件文件（.vue） | **PascalCase** | `ProjectListView.vue`, `MainLayout.vue` |
| 视图文件 | `XxxView.vue` / 列表 `XxxListView.vue` | `EnvironmentListView.vue` |
| composable | `useXxx.ts` | `useProjects.ts` |
| Pinia store | `defineStore('camelCase', ...)`，文件 `xxx.ts` | `useAuthStore` / `auth.ts` |
| 常量 | **UPPER_SNAKE_CASE** | `API_BASE_URL` |
| CSS 自定义属性 | `--kebab-case` | `--color-primary` |
| 路由 path / name | **kebab-case** | `/environments`, `name: 'project-detail'` |
| **接口字段（JSON）** | **camelCase** | `repoUrl`, `defaultBranch`, `createdAt` |

- 模板优先使用 Element Plus 组件（`el-table`/`el-form`/`el-steps` 等），避免自造轮子。
- 颜色/圆角/间距一律用 `theme.css` 的 CSS 变量，**禁止硬编码颜色**。
- 类型尽量从 `@/types` 复用；`@/` 是 `src/` 别名。

### 后端（Python）
| 对象 | 约定 | 示例 |
| --- | --- | --- |
| 变量 / 函数 / 方法 | **snake_case** | `project_id`, `list_projects()` |
| 类 / Pydantic 模型 / ORM 模型 | **PascalCase** | `class Project`, `class SandboxPolicy` |
| 常量 / 模块级私有样例 | **UPPER_SNAKE_CASE** | `API_V1_PREFIX`, `_FALLBACK` |
| 模块 / 文件 | **snake_case** | `build_environment.py` |
| 数据库表 / 列 | **snake_case**（复数表名） | `projects`, `default_branch` |
| 路由 path | **kebab/snake 小写** | `/api/v1/projects/{project_id}` |

- **边界转换**：Python 内部一律 `snake_case`；对前端的 JSON 用 camelCase 别名暴露。
  - Pydantic schema 用 `Field(alias="camelCase")` + `model_config = {"populate_by_name": True}`；响应默认 `by_alias=True`。
- 全部函数加类型注解；公共函数写简短 docstring（中文可）。
- endpoint 必须声明 `response_model` 与 `summary`。

---

## 4. 常用命令

### 前端（在仓库根目录，npm workspace）
```bash
npm install            # 安装前端依赖
npm run dev            # 开发服务器 → http://localhost:5173（HMR）
npm run build          # 生产构建（先 vue-tsc 类型检查）
npm run preview        # 预览构建产物
npm run type-check     # 仅类型检查（vue-tsc --noEmit）
npm run lint           # ESLint 自动修复
```

### 后端（在 `backend/`，建议先建并激活 venv）
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                                   # 配置 DATABASE_URL

alembic revision --autogenerate -m "describe change"   # 模型改动后生成迁移
alembic upgrade head                                   # 应用迁移
uvicorn app.main:app --reload                          # 开发服务器 → :8000（文档 /docs）
pytest                                                 # 运行测试
```

### 根目录快捷脚本（代理后端）
```bash
npm run backend:install   # pip install -r backend/requirements.txt
npm run backend:dev       # uvicorn --reload
npm run backend:test      # pytest
```

### 容器化（含 PostgreSQL）
```bash
cd deploy && docker compose up --build
# 前端 :8080 · 后端 :8000 · Postgres :5432
```

---

## 5. 工作约定（务必遵守）

- **改完即验**：动前端跑 `npm run type-check`；动后端跑 `pytest`。提交前两者都要绿。
- **改 ORM 模型**必须配套 `alembic revision --autogenerate` 生成迁移，不要手改数据库。
- **DB 不可用时**项目接口会降级返回样例数据（PRD §13.3）；新增需读库的接口保持同类容错。
- **新增领域模块**时四处同步：`models/` + `schemas/` + `services/` + `api/v1/endpoints/`，并在 `router.py` 注册；前端在 `views/` + `api/` + `router` 对应补齐。
- 遵循 PRD 安全约束：上下文权限过滤、沙箱默认禁公网、敏感信息脱敏、AI 不直接写保护分支。
- 不引入未经讨论的新框架/大型依赖；优先复用现有封装（axios `client.ts`、`get_db`、`theme.css` token）。
- 注释与文案以中文为主，与现有代码风格保持一致。
