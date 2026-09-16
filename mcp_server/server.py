"""精卫 FDE 平台 · MCP stdio 适配器（OpenCode / IDE 联动）。

把平台能力暴露为 MCP 工具。OpenCode 启动本程序作为 MCP server；
本程序仅作为 REST 客户端调用平台 API（带 PAT + X-JW-Source: opencode），
鉴权、项目策略绑定、审计全部发生在平台服务端 —— 单一治理平面。

环境变量：
  JW_API_URL  平台 API 基址（默认 http://localhost:8000/api/v1）
  JW_TOKEN    个人访问令牌（在「集成接入」页签发）
"""

from __future__ import annotations

import os
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

API_URL = os.environ.get("JW_API_URL", "http://localhost:8000/api/v1").rstrip("/")
TOKEN = os.environ.get("JW_TOKEN", "")

mcp = FastMCP("jingwei-fde")


def _headers() -> dict[str, str]:
    h = {"X-JW-Source": "opencode"}
    if TOKEN:
        h["Authorization"] = f"Bearer {TOKEN}"
    return h


async def _request(method: str, path: str, **kwargs: Any) -> Any:
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.request(method, f"{API_URL}{path}", headers=_headers(), **kwargs)
        resp.raise_for_status()
        if resp.status_code == 204 or not resp.content:
            return {"ok": True}
        return resp.json()


@mcp.tool()
async def list_projects() -> list[dict]:
    """列出当前用户可见的项目。"""
    return await _request("GET", "/projects")


@mcp.tool()
async def ask(
    project_id: str,
    question: str,
    branch: str = "main",
    context_sources: list[str] | None = None,
    collections: list[str] | None = None,
) -> dict:
    """在指定项目下做受治理的代码问答，返回回答与代码/文档引用（命中按权限过滤）。"""
    body = {
        "projectId": project_id,
        "branch": branch,
        "taskType": "code_qa",
        "question": question,
        "contextSources": context_sources or ["repo"],
        "collections": collections or [],
    }
    return await _request("POST", "/workbench/ask", json=body)


@mcp.tool()
async def create_task(
    project_id: str,
    description: str,
    type: str = "bugfix",
    branch: str = "main",
    mode: str = "coordination",
) -> dict:
    """提交 Agent 任务到平台。mode=coordination（协调，client-side，状态镜像 GitLab）/ hosted（平台沙箱执行）。全程审计。"""
    body = {"projectId": project_id, "type": type, "mode": mode, "branch": branch, "description": description}
    return await _request("POST", "/tasks", json=body)


@mcp.tool()
async def task_status(task_id: str) -> dict:
    """查询任务状态与执行计划。"""
    return await _request("GET", f"/tasks/{task_id}")


@mcp.tool()
async def task_diff(task_id: str) -> list[dict]:
    """获取任务生成的文件变更（Diff）。"""
    task = await _request("GET", f"/tasks/{task_id}")
    return task.get("changedFiles", [])


@mcp.tool()
async def create_pr(task_id: str) -> dict:
    """为任务创建 PR/MR（需用户确认；写入临时分支，不直接改保护分支）。"""
    return await _request("POST", f"/tasks/{task_id}/pr")


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
