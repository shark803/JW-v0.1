# 架构与模块映射

本文件把 PRD（`AI_Coding_Platform_PRD_V0.2.docx`）的逻辑架构映射到代码目录，作为团队协作的索引。

## 逻辑架构

```
开发者入口（Web 工作台 / IDE 插件 / CLI / PR Bot）
        │
        ▼
AI Coding Platform（本仓库）
  ├─ 项目配置中心       仓库 / 权限 / 索引 / 功能 / 环境包 / 沙箱策略
  ├─ 代码上下文服务     仓库同步 / 增量索引 / 语义·关键词·符号检索
  ├─ 文档知识库联动     知识库绑定 / 权限映射 / 文档检索 / 引用追踪
  ├─ Skill 中心        导入 / 版本管理 / 项目选择 / 适配校验
  ├─ Agent 编排服务     计划 / 审批 / 执行 / Diff / 测试 / PR
  ├─ 轻量沙箱服务       临时 workspace / 命令白名单 / 离线环境包挂载
  ├─ 审计风控服务       日志 / 拦截 / 脱敏 / 风险事件
  └─ 统计分析服务       使用量 / 成功率 / 采纳率 / 失败原因
        │
        ├──► 已有模型网关（外部，不在本平台管理）
        ├──► 代码仓库 / 权限系统
        ├──► 既有文档知识库 / Wiki
        ├──► Skill 包仓库 / 内网模板库
        ├──► 内网制品库 / 镜像仓库 / 依赖缓存
        └──► CI/CD / 安全扫描（可选）
```

## 一级导航 ↔ 前端 ↔ 后端

| 一级导航 | 前端 `frontend/src/views/` | 后端 `backend/app/api/v1/endpoints/` |
| --- | --- | --- |
| 首页 | `home/` | `stats.py`（概览聚合） |
| 项目 | `projects/` | `projects.py` |
| AI 任务 | `tasks/` | `tasks.py` |
| 开发者工作台 | `workbench/` | `tasks.py` / `knowledge.py` |
| 环境包 | `environments/` | `environments.py` |
| 沙箱策略 | `sandbox/` | `sandbox.py` |
| 知识库联动 | `knowledge/` | `knowledge.py` |
| Skills | `skills/` | `skills.py` |
| 审计 | `audit/` | `audit.py` |
| 统计 | `stats/` | `stats.py` |
| 系统设置 | `settings/` | `settings.py` |

## 核心实体（数据模型，见 PRD §12）

`Project` · `ProjectAIConfig` · `Repository` · `CodeIndex` · `BuildEnvironment` ·
`SandboxPolicy` · `AgentTask` · `AuditEvent` · `KnowledgeBaseBinding` ·
`SkillDefinition` · `ProjectSkillBinding`

后端 Pydantic 契约位于 `backend/app/schemas/`，业务逻辑位于 `backend/app/services/`。

## Agent 执行引擎（容器隔离，PRD §9）

批准计划后的真实执行由两支 service 承载，边界严格区分「受信任宿主」与「不可信容器」：

| 环节 | 位置 | 说明 |
| --- | --- | --- |
| clone / 调模型改码（`git apply`）/ diff / commit·push | 受信任宿主 | `execution_service.py` · `task_service.apply_to_branch` |
| build / test / lint | 隔离容器 | `sandbox_runner.py`：`docker run --rm --network none` + CPU/内存/pids/超时 + 命令白名单 + 用完即删 |

- 端点：`POST /tasks/{id}/execute`（执行）、`POST /tasks/{id}/apply`（应用到 ai/* 临时分支）、`GET /tasks/{id}/patch`（下载 Patch）。
- 无 docker（守护进程不可用/无权限）时任务置 `Failed` 并报「沙箱不可用」，**不降级为宿主直跑**；后端进程所在用户需加入 docker 组。
- 镜像取项目绑定的环境包 `image`；命令取环境包 `commands.build/test/lint`；资源/白名单/阈值取项目绑定的沙箱策略。

## OpenCode 联动（client-side + 集中同步）

- 开发区「OpenCode 工作区」生成受治理 `opencode.jsonc`（`opencode_service`）；OpenCode 跑本机、改本地 checkout。
- 集中同步：本机 `aic opencode sync` 桥把会话/消息推给平台 `POST /opencode/sessions/sync` 等
  （`opencode_sync_service` + `opencode_sessions` 表），平台按目录/仓库归项目、写审计；前端「集中会话」跨入口可见。
- 端点：`/opencode/sessions*`（同步 + 集中管理列表/详情）。详见 `docs/USER_GUIDE.md` §7.1/§7.2。

## 工作台内嵌 Web IDE（真实代码）

- 工作台「开发」Tab（`views/workbench/DevWorkspace.vue`）三栏联动：左=代码树/知识库、中=Monaco 多标签、右=AI 助手；
  取代原「AI 问答」「代码」两个 Tab。
- 代码：`GET /projects/{id}/repo/tree|file`、`POST …/repo/commit`（在线编辑提交，**仅 `ai/*` 分支**，保护分支只读，写审计），逻辑复用 `gitlab_service.get_tree/get_file/commit_file`。
- AI：`workbench_service.ask` 支持 `currentFile` + `taskType`（code_qa/doc_gen/codegen），感知当前打开文件；codegen 结果可「应用到编辑器」。
- 知识库：`GET /knowledge/test-search`（占位命中）+ 项目绑定集合纳入 AI 上下文。前端 Monaco 离线打包 `utils/monaco.ts`。

## Agent 执行状态机（PRD §10.3）

```
Created → ContextRetrieving → Planning → WaitingForPlanApproval
       → SandboxPreparing → Editing → Testing → Fixing(可选)
       → DiffGenerated → WaitingForUserConfirmation
       → PRCreated / PatchDownloaded / Rejected / Failed
```

## 后续版本（非 MVP）

多 Agent 协作、复杂 CI 自动修复、跨仓库重构、自动 Merge、图形化 Prompt 编排、
私有插件市场等均**不在 V0.1**，详见 PRD §14.2 / §14.3。
