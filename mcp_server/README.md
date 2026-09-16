# 精卫 FDE 平台 · MCP 适配器（OpenCode 联动）

把平台能力以 **MCP 工具**暴露给 OpenCode（及其他 MCP 客户端）。OpenCode 自行下载安装，
通过本适配器接入平台——**提交任务、代码问答、建 PR 都经平台、受同一项目策略约束并被审计**。

## 工作方式

```
OpenCode ──(MCP/stdio)──▶ mcp_server/server.py ──(REST + PAT)──▶ 精卫 FDE 平台
                                                  鉴权 / 项目策略绑定 / 审计 都在平台服务端
```

适配器只是 REST 客户端，不持有任何业务逻辑——治理是单一平面。

## 暴露的工具

| 工具 | 说明 |
| --- | --- |
| `list_projects` | 列出可见项目 |
| `ask` | 受治理代码问答（带代码/文档引用，权限过滤） |
| `create_task` | 提交 Agent 任务（自动绑定项目沙箱/环境，全程审计） |
| `task_status` | 查询任务状态与计划 |
| `task_diff` | 获取任务文件变更 |
| `create_pr` | 为任务创建 PR/MR |

## 安装

```bash
pip install mcp httpx
```

## 在「集成接入」页签发一个访问令牌（PAT），然后配置 OpenCode

OpenCode 的 `opencode.json`（或 `~/.config/opencode/opencode.json`）增加 mcp 配置：

```json
{
  "mcp": {
    "jingwei-fde": {
      "type": "local",
      "command": ["python", "/绝对路径/JW-v0.1/mcp_server/server.py"],
      "environment": {
        "JW_API_URL": "http://<平台地址>:8000/api/v1",
        "JW_TOKEN": "jwpat_xxx.xxxxxxxx"
      }
    }
  }
}
```

之后在 OpenCode 中即可调用上述工具：选择项目 → 提问 / 提交任务 / 查看 Diff / 建 PR，
所有动作在平台「审计」页以 `source=opencode` 记录。

## 本地自测（不依赖 OpenCode）

```bash
JW_API_URL=http://localhost:8000/api/v1 JW_TOKEN=<你的PAT> python mcp_server/selfcheck.py
```

## 一键接入（开发区「OpenCode 工作区」）

除手工配置外，平台 **开发者工作台 → OpenCode 工作区** 可对选定项目一键生成受治理的
`opencode.jsonc`（自动挂本适配器 + 模型走平台网关 + 写操作需确认）、启动命令与一次性 PAT，
并在网页内嵌会话直接对话；同一本地 `opencode serve` 亦可被官方 VSCode 插件连接、会话同步。
详见 `docs/USER_GUIDE.md` §7.1。

## 后续增强

当前为 stdio 适配器（内网/离线友好、随仓库发布）。后续可改为平台直接暴露
远程 HTTP/SSE MCP 端点，OpenCode 直连 URL + 令牌，无需本地适配器。
