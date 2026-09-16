"""OpenCode 工作区服务：为项目生成**受治理**的 OpenCode 配置（client-side 联动）。

方向（见项目记忆 opencode-ide-integration-intent + 里程碑 M1）：OpenCode 跑在开发者本机、改本地真实
checkout；平台通过以下方式治理：
- 挂载平台 MCP 治理工具（`mcp_server/server.py`，带 PAT + X-JW-Source=opencode）→ 提交任务/建 PR 等受治理动作经平台、被审计；
- 模型走平台模型网关（openai 兼容 provider，密钥服务端解密后下发）；
- 写类操作按项目策略需人工确认（permission）。

平台不中转会话流量（浏览器/VSCode 直连本机 serve），只负责发配置 + 观测/审计 —— 单一治理平面。
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException

from app.core.config import settings
from app.core.security import Principal, decrypt_secret, hash_secret, new_token
from app.repositories import Repositories
from app.schemas.audit import RiskLevel
from app.schemas.token import AccessToken
from app.services import audit_service

_SERVE_PORT = 4599
_DEFAULT_SERVE_URL = f"http://127.0.0.1:{_SERVE_PORT}"


def _mcp_server_path() -> str:
    """仓库内 MCP 适配器绝对路径（backend/app/services/ → 上溯 3 层到仓库根）。"""
    return str(Path(__file__).resolve().parents[3] / "mcp_server" / "server.py")


def _platform_web_origin() -> str:
    """平台 Web 源（用于 opencode serve 的 --cors）。取 CORS 配置首项。"""
    origins = settings.cors_origin_list
    return origins[0] if origins else "http://localhost:5173"


def _platform_api_url() -> str:
    """平台 API 基址（供 MCP 适配器回调）。开发默认本机 8000。"""
    return f"http://localhost:8000{settings.api_v1_prefix}"


async def _issue_pat(repos: Repositories, owner: str, name: str) -> str:
    """签发一个归属当前用户的 PAT，返回明文（仅此次可得）。"""
    token_id, secret, full = new_token()
    record = AccessToken(
        id=token_id,
        name=name,
        owner=owner,
        scopes=["*"],
        created_at=datetime.now(timezone.utc),
        last_used_at=None,
        revoked=False,
        secret_hash=hash_secret(secret),
    )
    await repos.tokens.add(record)
    return full


async def build_workspace(
    repos: Repositories,
    principal: Principal,
    project_id: str,
) -> dict:
    """生成项目级受治理 OpenCode 配置 + 启动命令 + 一次性 PAT。"""
    project = await repos.projects.get(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project not found")

    pat = await _issue_pat(repos, principal.user, f"opencode-{project.id}")

    # opencode.jsonc 片段
    config: dict = {
        "$schema": "https://opencode.ai/config.json",
        "mcp": {
            "jingwei-fde": {
                "type": "local",
                "command": ["python", _mcp_server_path()],
                "environment": {
                    "JW_API_URL": _platform_api_url(),
                    "JW_TOKEN": pat,
                },
                "enabled": True,
            }
        },
        # 写类操作按 PRD「人工确认」：编辑/命令需确认
        "permission": {
            "edit": "ask",
            "bash": "ask",
            "webfetch": "ask",
        },
    }

    # 模型走平台网关（已配置才注入；否则沿用开发者本地 provider）
    gw = (await repos.settings.get()).model_gateway
    key = decrypt_secret(gw.api_key)
    default_model = ""
    if gw.base_url and key and gw.chat_model:
        base = gw.base_url.rstrip("/")
        if not base.endswith("/v1"):
            base += "/v1"
        model_id = gw.chat_model
        config["provider"] = {
            "jingwei-gateway": {
                "npm": "@ai-sdk/openai-compatible",
                "name": "精卫模型网关",
                "options": {"baseURL": base, "apiKey": key},
                "models": {model_id: {"name": model_id}},
            }
        }
        default_model = f"jingwei-gateway/{model_id}"
        config["model"] = default_model

    origin = _platform_web_origin()
    launch_command = (
        f"opencode serve --hostname 127.0.0.1 --port {_SERVE_PORT} --cors {origin}"
    )

    await audit_service.record(
        repos,
        source="web",
        user=principal.user,
        project=project.name,
        event_type="生成 OpenCode 工作区配置",
        risk=RiskLevel.mid,
        detail=f"project={project.id} · model={default_model or '本地默认'}",
    )

    return {
        "projectId": project.id,
        "projectName": project.name,
        "repoUrl": project.repo_url,
        "config": config,
        "launchCommand": launch_command,
        "token": pat,
        "defaultServeUrl": _DEFAULT_SERVE_URL,
        "platformOrigin": origin,
        "model": default_model,
    }
