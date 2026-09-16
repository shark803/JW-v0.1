# 精卫 FDE 平台 · 完整使用说明

> 企业内网 AI Coding 管理与协作平台。以**项目为中心**，统一治理 Web / OpenCode(IDE) / CLI 三个入口；接入 GitLab 与大模型网关，全程鉴权与审计。
>
> 版本：V0.1 · 依据 PRD `AI_Coding_Platform_PRD_V0.2.docx`

---

## 目录
1. [系统概述与架构](#1-系统概述与架构)
2. [环境与启动](#2-环境与启动)
3. [登录与角色](#3-登录与角色)
4. [功能模块一览](#4-功能模块一览)
5. [配置：GitLab 代码仓库](#5-配置gitlab-代码仓库)
6. [配置：大模型网关](#6-配置大模型网关)
7. [配置：OpenCode（IDE 联动）](#7-配置opencodeide-联动)
8. [配置：CLI（aic）](#8-配置cliaic)
9. [典型操作链路](#9-典型操作链路)
10. [安全与治理](#10-安全与治理)
11. [故障排查](#11-故障排查)
12. [现状：已打通 vs 占位](#12-现状已打通-vs-占位)

---

## 1. 系统概述与架构

精卫是**治理与审计平面**：开发者可从 **Web 工作台 / OpenCode(IDE) / CLI** 三个入口使用 AI Coding 能力，但「提交任务、与代码仓库交互」都经平台，受**同一项目策略**（环境包/沙箱/权限）约束并被审计。

```
        ┌── Web 工作台 ──┐
开发者 ─┼── OpenCode(MCP) ┼──►  精卫平台(FastAPI :8000)  ──► GitLab(:8929)   建MR/读分支
        └── CLI (aic) ───┘        鉴权·项目策略·审计            │
                                        └──► 大模型网关(真实)  问答/执行计划

开发者 ── IDE(git push) ───────────────────────────────►  GitLab(:8929)   直接提交（不经平台）
```

**技术栈**：前端 Vue3 + Vite + TS + Element Plus；后端 FastAPI + Pydantic v2；存储 PostgreSQL（SQLAlchemy async，走仓储适配层，可切内存）。

---

## 2. 环境与启动

### 组件与端口
| 组件 | 地址 | 说明 |
| --- | --- | --- |
| 前端 | http://localhost:5173 | Vite dev server |
| 后端 API | http://localhost:8000 | FastAPI（文档 `/docs`） |
| PostgreSQL | localhost:5432 | jw/jw/jw_fde |
| GitLab | http://localhost:8929 | 配套代码仓库 |

### 启动步骤
```bash
# 1) 数据库（Docker，需 sudo）
sudo docker compose -f deploy/postgres.dev.yml up -d

# 2) 后端（首次建表 + 灌种子）
cd backend
cp .env.example .env          # 设 STORAGE_BACKEND=postgres、AUTH_REQUIRED=true
alembic upgrade head
python -m app.db.seed
uvicorn app.main:app --reload   # → :8000

# 3) 前端
cd .. && npm install
npm run dev                     # → :5173
```

> 存储后端由 `backend/.env` 的 `STORAGE_BACKEND=memory|postgres` 切换；`memory` 无需数据库、重启重置，适合快速试用。

---

## 3. 登录与角色

打开 http://localhost:5173 → 自动跳登录页。**演示账号密码 = 用户名 + 123**：

| 账号 | 角色 | 可见菜单 |
| --- | --- | --- |
| `admin` | 系统管理员 | 全部 |
| `zhangsan` | 项目管理员 | 首页/项目管理/子任务/工作台/知识库/Skills/审计/统计/集成接入 |
| `lisi` | 开发者 | 首页/子任务管理/工作台/集成接入 |
| `wangwu` | Reviewer | 首页/子任务管理 |
| `auditor` | 审计员 | 首页/审计/统计 |

- **全站强制登录**：未登录访问任何页面都会跳登录。
- **按角色控制菜单**：侧栏只显示当前角色可见项。
- **接口级权限**：写/敏感接口按角色放行（如开发者无法建项目/改设置 → 403）。
- **用户管理**：admin 在「用户管理」页可增删用户、改角色、重置密码、启停。

---

## 4. 功能模块一览

| 菜单 | 用途 |
| --- | --- |
| 首页 | 概览卡片、最近项目、我的任务、异常提醒 |
| 项目管理 | 项目列表、9 步新建向导、**查看**（概览/真实分支/相关任务/审计）、**配置**（改信息+绑定环境包/沙箱） |
| 子任务管理 | Agent 任务列表 + 详情（计划审批、执行日志、Diff、测试、PR、审计） |
| 开发者工作台 | 代码问答（真实模型）、生成任务、上下文/知识库/Skill 选择 |
| 环境包 | 离线构建环境包注册、校验、绑定 |
| 沙箱策略 | 命令白名单、网络策略、资源限制、人工确认 |
| 知识库联动 | 绑定既有文档集合、权限模式、检索/引用策略 |
| Skills | Skill 导入、发布/废弃、语言栈适配 |
| 审计 | AI 调用/命令/Diff/风险事件查询，按项目/风险/**来源**(web/opencode/cli) 筛选 |
| 统计 | 平台/效果/安全指标、失败原因与环境包使用分布 |
| 系统设置 | SSO、**代码平台连接器(GitLab)**、**模型网关**、制品库、平台参数 |
| 集成接入 | 访问令牌(PAT)签发/吊销、OpenCode MCP 配置片段、CLI 用法 |
| 用户管理 | 用户增删改、角色、密码（仅系统管理员） |

---

## 5. 配置：GitLab 代码仓库

### 5.1 起 GitLab（需 sudo，一次性）
```bash
sudo docker compose -f deploy/gitlab.dev.yml up -d
sudo bash deploy/gitlab-bootstrap.sh     # 铸 root API 令牌 → /tmp/jw_gitlab_token
bash deploy/gitlab-harden.sh             # 建 group/服务账号/受限 CI 令牌 → /tmp/jw_gitlab_ci_token
```

### 5.2 精卫接 GitLab（Web）
admin 登录 → **系统设置 → 代码平台连接器**：
- 平台 = GitLab，地址 = `http://localhost:8929`
- **访问令牌** = CI 令牌（`cat /tmp/jw_gitlab_ci_token`）→ **保存**（加密存储、不回显）
- 点 **测试连接** → 显示 `连接成功：GitLab 17.8.1`

### 5.3 建项目并绑定仓库
**项目管理 → 新建项目**：第 1 步「选择代码仓库」会**真实检索已配置的 GitLab**（`GET /settings/code-platform/repos`）
列出可见仓库，选中即绑定其真实 `http_url_to_repo`（如 `http://localhost:8929/fde/fde-demo.git`）与默认分支；
后续该项目的**分支读取 / clone / MR** 均直接对接该 GitLab。若列表为空或报错，先到**系统设置**配置并测试 GitLab 连接。
对已有项目点**配置**可绑定环境包/沙箱。

### 5.4 项目统一配置（环境包 / 沙箱 / Skills / MCP）

**项目管理 → 某项目 → 配置**，在「策略绑定」区一处配齐，落实"同一项目同一策略"（Web/OpenCode/CLI 一致）：

| 维度 | 怎么配 | 平台如何使用 |
| --- | --- | --- |
| **环境包** | 下拉选已注册环境包 | 建任务时 stamp；容器执行取其镜像 + build/test/lint 命令 |
| **沙箱策略** | 下拉选沙箱策略 | 建任务时 stamp；执行取其资源限制 / 命令白名单 / 审批阈值 / 网络策略 |
| **Skills** | 多选该项目启用的 Skills | 随项目绑定持久化（`Project.skillIds`），供 Agent/工作区使用 |
| **MCP** | 无需手选——**治理 MCP（jingwei-fde）随 OpenCode 工作区按项目自动注入** | 见「开发者工作台 → OpenCode 工作区 → 生成配置」 |

保存后：项目详情/建任务/执行/OpenCode 工作区都会读到这套统一策略。新建向导第 7 步的 Skills 为推荐项，
权威绑定以**项目配置页**为准。

---

## 6. 配置：大模型网关

admin 登录 → **系统设置 → 模型网关引用**：
- **网关地址**：如 `https://www.dmxapi.cn`（含 `/v1` 会自动去重）
- **协议**：OpenAI 兼容（`/v1/chat/completions`, Bearer）或 Anthropic 兼容（`/v1/messages`, x-api-key）
- **Chat 模型**：如 `gpt-4o-mini` 或 `claude-haiku-4-5-20251001`
- **API Key**：粘贴密钥 → **保存**（加密存储、密码框隐藏、不回显；留空=保持不变）
- 点 **测试连接** → 显示 `连接成功：<协议> · <模型> · 回复「…」`

配好后，**代码问答**与 **Agent 执行计划**即为真实模型输出。

---

## 7. 配置：OpenCode（IDE 联动）

OpenCode（opencode.ai，开源终端/IDE AI agent，原生支持 MCP）由用户自行下载。

1. **集成接入** 页 → 新建访问令牌(PAT) → 复制明文（仅显示一次）
2. OpenCode 的 `opencode.json` 增加（片段可在集成接入页「复制配置」）：
```json
{ "mcp": { "jingwei-fde": {
  "type": "local",
  "command": ["python", "/home/shark803/Agents_Dev/JW-v0.1/mcp_server/server.py"],
  "environment": {
    "JW_API_URL": "http://localhost:8000/api/v1",
    "JW_TOKEN": "<你的PAT>"
  }
}}}
```
3. 依赖：`pip install -r mcp_server/requirements.txt`

之后 OpenCode 里可调工具：`list_projects` / `ask` / `create_task` / `task_status` / `task_diff` / `create_pr`，全程在审计页以 `source=opencode` 记录。

### 7.1 开发区「OpenCode 工作区」（M1 · client-side 联动，一键配置 + 内嵌会话）

在 **开发者工作台 → OpenCode 工作区** 页，可一键把 OpenCode 接入平台并在网页里直接对话：

1. 选项目 →「生成配置」：平台返回受治理的 `opencode.jsonc`（自动挂 **平台 MCP 治理工具** + **模型走平台网关** + 写操作 `permission: ask`）、**启动命令**、以及一次性 **PAT**。
2. 把 `opencode.jsonc` 写入该项目本地 checkout，运行启动命令（已含 `--cors <平台源>`）：
   ```bash
   opencode serve --hostname 127.0.0.1 --port 4599 --cors http://localhost:5173
   ```
3. 回到页面「连接」（默认 `http://127.0.0.1:4599`）→ 列出/新建会话 → 直接发指令；OpenCode 在**本地真实 checkout** 上干活，改的是本地文件。
4. **与 VSCode 同步**：官方 OpenCode VSCode 插件连同一个本地 serve 即共享会话/历史 —— 平台会话列表里能看到插件建的会话。

要点与注意：
- **联动模型**：OpenCode 跑在开发者本机（client-side），平台通过其加载的 MCP 工具 + 模型网关做**治理与审计**，不中转会话流量。
- **安全**：生成的配置内含解密后的网关密钥与 PAT（会写入本地 `opencode.jsonc`），仅本地保存、勿提交入库；生产建议后续改走「平台模型代理」（里程碑 M2）。serve 生产环境请设 `OPENCODE_SERVER_PASSWORD`。
- **依赖**：MCP 适配器需 `pip install -r mcp_server/requirements.txt`（否则治理工具不加载）。
- 说明：企业 deepseek 网关的密钥偶发瞬时 401，页面以错误气泡提示，重试即可。

### 7.2 让 VSCode / CLI 受平台治理并集中同步（c + d）

VSCode / CLI / 网页开发区连的是**同一个本机 `opencode serve`**，所以只要给本机 OpenCode 配好治理、
再跑一个同步桥，平台就能**集中管理**所有入口的会话与活动（跨 VSCode/CLI/Web）。

1. **治理接入（一次）**：把 §7.1「生成配置」得到的 `mcp` + `provider` 片段合并进**全局**
   `~/.config/opencode/opencode.jsonc`（VSCode/CLI/TUI 都读它）→ OpenCode 即挂平台 MCP 治理工具、模型走网关。
2. **登录 CLI**：`aic login --token <PAT> --url http://<平台>:8000/api/v1`。
3. **启动同步桥（常驻）**：
   ```bash
   aic opencode sync --watch --serve http://127.0.0.1:<本机serve端口>   # 默认 45625
   # 后台常驻：nohup aic opencode sync --watch >/tmp/aic-sync.log 2>&1 &
   ```
   桥会把本机 OpenCode 会话/消息推送到平台（`X-JW-Source: opencode`），平台按**工作目录/仓库**归到项目、写审计。
   仅镜像标题+消息文本+工具名（脱敏）；`--no-messages` 可只同步会话元数据。
4. **平台集中查看**：开发者工作台 → OpenCode 工作区 → 顶部「**集中会话（跨 VSCode/CLI/Web，已同步）**」，
   可见来源/项目/目录/模型/消息数/最近活动，点开看消息；审计页以 `source=opencode` 记录。

> 说明：平台够不到开发者本机 localhost，故同步是**从本机推**（桥需常驻）。本步为观测/镜像 + 集中管理，
> 平台不反向操控本机会话。

### 7.4 工作台「开发」Tab —— 代码 + 知识库 + AI 一体（统一开发工作区）

**开发者工作台 → 开发**：把代码、知识库、AI 助手整合到一页三栏联动（原「AI 问答」「代码」两个 Tab 已合并）：
- **顶栏**：选项目 + 分支 + 目标 `ai/edit-<用户名>` 分支 +「保存并提交」。
- **左栏（资源）**：
  - 「代码」：真实 GitLab **文件树**（懒加载 `GET /projects/{id}/repo/tree`）→ 点开在中栏 Monaco 打开。
  - 「知识库」：项目已绑定集合（勾选「纳入 AI 上下文」）+ 关键词检索文档命中（`GET /knowledge/test-search`，
    权限过滤；点开在中栏以只读文档卡查看，含原文链接）。
- **中栏（Monaco 编辑器）**：多标签、语法高亮、脏标记；代码可编辑，文档只读；二进制/超大只读。
- **右栏（AI 助手）**：自动带上**当前打开文件**与**所选知识库集合**为上下文；三个动作：
  - **问答**（`code_qa`）：基于当前文件/知识库回答，气泡标「真实模型 · <model>」。
  - **生成文档**（`doc_gen`）：产出 Markdown。
  - **生成/改代码**（`codegen`）：返回整文件新代码 →「**应用到编辑器**」写入当前标签 → 复核后「保存并提交」。
- **提交**：编辑后保存 → 提交到 **`ai/*` 临时分支**（`POST /projects/{id}/repo/commit`，保护分支只读、写审计「在线编辑提交」）；
  「查看提交」跳 GitLab；后续可把 `ai/*` 建 MR。

> 说明：读写经平台令牌、受 GitLab 权限约束；知识库全文库为后续能力（当前显示检索命中元数据+链接）。
> 复杂重构/终端/LSP 仍建议本地 VSCode + OpenCode（§7.3）；OpenCode 本机联动见「OpenCode 工作区」Tab（§7.1/§7.2）。

### 7.5 本地 Agent：OpenCode / Pi（可选其一）

**开发者工作台 → 本地 Agent** 顶部可切「OpenCode」或「Pi」，两者都由平台按项目生成受治理配置：

| | OpenCode | Pi（@earendil-works/pi-coding-agent） |
| --- | --- | --- |
| 治理钩子 | **MCP**（jingwei-fde）+ 模型网关 provider + permission | **无 MCP/serve**：模型网关(`~/.pi/agent/models.json`) + `.pi/AGENTS.md` + Skills + `aic` + `JW-Task` 约定 |
| 内嵌会话/同步 | 有（本机 serve，集中会话） | 无（interactive/print/RPC） |
| Skills | `.agents/skills/`（Agent Skills 标准） | `.pi/skills/<name>/SKILL.md`（同标准） |

**Pi 用法**：选 Pi → 生成配置 → 安装 `npm i -g --ignore-scripts @earendil-works/pi-coding-agent` →
把 `models.json` 写入 `~/.pi/agent/`、`.pi/AGENTS.md` 与各 `SKILL.md` 写入 checkout → `cd <checkout> && pi`。
模型走平台网关；治理动作用 `aic`（提交任务/建 PR）；提交带 `JW-Task:<任务ID>` 关联平台任务。

**Pi 会话集中同步**（pi 无 serve，从本机推）：`aic pi sync --watch [--task <任务ID>]` 解析
`~/.pi/agent/sessions/*.jsonl` 推送到平台（`source=pi`）→ 开发者工作台的「集中会话」与审计里可见（与 OpenCode 并列）。
`--task` 复用同一 git 钩子给该 checkout 提交自动补 `JW-Task`。

### 5.5 项目按栈预置 Skills（最佳实践）

新建项目时按第 8 步所选**技术栈自动预置一套 Skills**（用户可在**项目配置页**增删）：

| 栈 | 预置 Skills（+ 通用基线：code-review / pr-description / secure-coding） |
| --- | --- |
| Java | java-spring-bugfix、junit-mockito-unittest |
| Python | python-bugfix、pytest-unittest、fastapi-endpoint |
| Vue/Node | vue-component-gen、vitest-unittest、frontend-review |

这些 Skills 以 **Agent Skills 标准 SKILL.md** 落地，OpenCode 与 Pi 皆可消费；也随本地 Agent 工作区一并生成。

### 7.3 完整本地工作流：clone → VSCode/OpenCode → 治理 → 同步

一条龙把「平台里的项目」落到本地开发并纳入治理与集中同步：

1. **把仓库 clone 到本地**（用平台配置的 GitLab 令牌，无需手动拼 token）：
   ```bash
   aic project use <项目ID>          # 或直接在下条带上项目 ID
   aic project clone <项目ID> -d ./fde-demo
   code ./fde-demo                    # VSCode 打开
   ```
   `aic project clone` 调平台 `GET /projects/{id}/clone-info`：服务端用**配置的 GitLab base_url + 解密令牌**
   生成 `http://oauth2:<token>@<gitlab>/<ns>/<repo>.git` 并 `git clone`；动作记审计「生成克隆凭据」。
   （手动等价：`git clone "http://oauth2:$(cat /tmp/jw_gitlab_ci_token)@localhost:8929/fde/fde-demo.git"`）
2. **放治理配置**：在该目录放 §7.1 生成的 `opencode.jsonc`（或合并进全局），OpenCode 即挂平台 MCP + 模型走网关。
3. **起本机 serve + 同步桥**（§7.2）：`opencode serve …` + `aic opencode sync --watch`。
4. 之后在 VSCode/CLI 里的 OpenCode 会话，平台「集中会话」视图与审计都能看到，并按目录归到该项目。

> 安全：clone URL 含明文令牌、会写进该仓库 `.git/config`；平台已配**受限 CI 令牌**（read/write_repository）。
> 勿把带凭据的目录外传；生产建议改用凭据助手（`git config --global credential.helper store`）或后续「平台模型/仓库代理」。

---

## 8. 配置：CLI（aic）

```bash
pip install -e cli
aic login --token <你的PAT> --url http://localhost:8000/api/v1

aic project list
aic project use <项目ID>
aic project clone <项目ID> -d ./work        # 用平台令牌把仓库克隆到本地（供 VSCode/OpenCode）
aic ask "这个模块的幂等逻辑在哪里"          # 代码问答（真实模型）
aic task create -m "修复重复支付" --type bugfix --branch main   # 建任务（真实计划）
aic task status <任务ID>
aic task diff <任务ID>
aic task pr <任务ID>                         # 在 GitLab 真实建 MR
aic opencode sync --watch                    # 把本机 OpenCode 会话集中同步到平台
aic pi sync --watch                          # 把本机 Pi 会话集中同步到平台（source=pi）
```
所有命令带令牌与 `X-JW-Source: cli`，审计以 `source=cli` 记录。

---

## 9. 典型操作链路

### A. 治理链路（Web / OpenCode / CLI → 平台 → GitLab）
1. 选项目（已绑定 GitLab 仓库 + 环境包/沙箱）
2. **代码问答**（工作台 / `aic ask` / OpenCode `ask`）→ 真实模型回答
3. **建任务**（工作台「生成任务」/ `aic task create` / OpenCode `create_task`）→ 模型生成执行计划，任务自动绑定项目沙箱/环境
4. 在**子任务管理 → 任务详情**审批计划（「批准执行」）
5. **开始执行**（详情页「开始执行」）→ 平台在**隔离沙箱**中执行：宿主侧 clone → 调模型改码（`git apply`）→ 容器内跑 build/test/lint（`--network none` + 资源/白名单限制）→ 产出 Diff 与测试结果
6. 查看 **文件变更/测试结果/执行日志**；交付方式三选一：
   - **下载 Patch**（`GET /tasks/{id}/patch`，离线可用）
   - **应用到分支**（提交推送到 `ai/*` 临时分支，不写保护分支）
   - **创建 PR**（详情页「创建 PR」/ `aic task pr` / OpenCode `create_pr`）→ 在 GitLab 真实建 MR
7. 全过程在**审计**页可查（按来源/项目/风险筛选）

> **执行前置**：真实执行依赖 Docker——后端进程所在用户需加入 docker 组（`sudo usermod -aG docker $USER` 后重新登录）。
> 无 docker 时任务会置为 `Failed` 并在执行日志报「沙箱不可用」，**不会**降级到宿主直跑。

### B. 普通 git 链路（IDE 直接提交，不经平台）
```bash
git clone http://fde-ci:<CI令牌>@localhost:8929/fde/fde-demo.git
# 改代码
git commit -am "feat: xxx" && git push
```

### C. 提交关联到平台任务（VSCode/CLI 提交在「AI 任务」可见）
平台按**提交信息里的 task_id**关联真实提交（跨所有分支自动匹配，含 VSCode 推上来的）：
```bash
# 在提交信息带上任务标记（任务详情页「关联提交」Tab 可一键复制）
git commit -m "fix: 修复幂等

JW-Task: task_1783494099"
git push
```
平台侧：**AI 任务 → 任务详情 → 关联提交**（`GET /tasks/{id}/commits`）列出所有带该标记的真实提交（提交号/作者/说明/时间/跳 GitLab）。
平台自身为任务提交时（执行流 `apply_to_branch`）会自动追加该标记。项目维度的全部提交见**项目详情 → 提交记录**。

**免手写标记（推荐）**：同步桥绑定任务后会给会话 checkout 装 `prepare-commit-msg` 钩子，之后该目录里的提交（VSCode/OpenCode/CLI）**自动补** `JW-Task` 标记：
```bash
aic opencode sync --watch --task <任务ID>   # 给各会话 checkout 装 autotag 钩子
```
钩子非破坏性（只改未来提交、不改写历史、幂等；已有自定义同名钩子则不覆盖）；换任务重跑即更新，删 `.git/hooks/prepare-commit-msg` 即停用。

---

## 10. 安全与治理

- **身份**：本地用户名/密码登录；CLI/OpenCode 用个人访问令牌(PAT)。会话令牌与 PAT 同为 Bearer。
- **密钥保护**：GitLab 令牌、模型网关 API Key 均**加密存储**（Fernet），GET 不回显，仅标「已配置」。
- **审计归因**：每个动作记录用户 + **来源渠道**（web/opencode/cli）+ 风险等级。
- **统一策略**：任务无论从哪个入口创建，都绑定所属**项目的**环境包/沙箱（同一项目同一策略）。
- **角色矩阵**：写/敏感接口按角色放行；系统管理员隐式全权。
- **沙箱约束**（PRD）：默认禁公网、命令白名单、保护分支只读（AI 只产出 Diff/MR）。

---

## 11. 故障排查

| 现象 | 处理 |
| --- | --- |
| 页面一直跳登录 | 令牌过期/未登录，重新登录；确认后端 `AUTH_REQUIRED` 与前端同域 |
| 接口 401 | 令牌无效/过期；重新登录或重签 PAT |
| 接口 403 | 角色权限不足（如开发者改设置）；换管理员账号 |
| 代码问答是「演示回答」 | 模型网关未配置或测试失败 → 系统设置填网关+Key 并测试连接 |
| 任务计划只有 2 步固定文案 | 同上，网关未配 → 计划回退占位 |
| 建 PR 无 GitLab 链接 | 代码平台连接器未配/项目 repo 不在该 GitLab → 系统设置配 GitLab 并测试 |
| GitLab 起不来/铸令牌失败 | 需 sudo 起容器；首次启动 3-8 分钟；见 `deploy/gitlab-bootstrap.sh` |
| 后端连不上库 | 确认 Postgres 容器在跑、`DATABASE_URL` 正确、已 `alembic upgrade head` |

**验证脚本**（`deploy/`）：`gitlab-verify-integration.sh`（GitLab 建 MR）、`gateway-verify.sh`（网关真实调用）。

---

## 12. 现状：已打通 vs 占位

| 能力 | 状态 | 说明 |
| --- | --- | --- |
| 登录/角色/权限矩阵/用户管理 | ✅ 真实 | |
| 令牌/密钥加密存储 | ✅ 真实 | GitLab 令牌、网关 Key |
| 审计归因（来源/用户/风险） | ✅ 真实 | |
| GitLab 连接/读分支/建 MR | ✅ 真实 | |
| OpenCode(MCP) / CLI 入口 | ✅ 真实 | 统一治理 |
| **代码问答** | ✅ 真实模型 | 配网关后 |
| **Agent 执行计划生成** | ✅ 真实模型 | 配网关后 |
| 知识库检索（embedding/rerank） | ⚠️ 占位 | 返回演示命中；需接网关 embedding + 真实索引 |
| Agent 真实执行（拉码/改文件/跑测试） | ⚠️ 占位 | 任务不真的改代码；建的 MR 为空变更 |
| SSO / OIDC | ⚠️ 部分 | 授权码流已实现，需配真实 IdP 才端到端 |
| 制品库 / Webhook 接收 | ⚠️ 占位 | |

> **一句话**：身份治理、GitLab、三入口、代码问答与执行计划（真实模型）均已打通并可操作；**Agent 真实改代码执行**与**知识库真实检索**是后续两个主要缺口。

---

## 附：关键路径速查

| 内容 | 路径 |
| --- | --- |
| 后端服务/端点 | `backend/app/api/v1/endpoints/` |
| 业务逻辑（含网关/GitLab 调用） | `backend/app/services/` |
| 存储适配层 | `backend/app/repositories/`（`STORAGE_BACKEND` 切换） |
| 种子数据 | `backend/app/db/seed.py` |
| 前端页面 | `frontend/src/views/`（与一级导航一一对应） |
| MCP 适配器 | `mcp_server/`（`README.md` 有 OpenCode 配置） |
| CLI | `cli/`（`aic`） |
| GitLab/网关脚本 | `deploy/*.sh` |
| 开发规范 | 仓库根 `CLAUDE.md` |
