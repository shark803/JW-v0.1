"""Pi Coding Agent 工作区服务：为项目生成**受治理**的 Pi 配置（client-side 联动）。

Pi（@earendil-works/pi-coding-agent）与 OpenCode 接入模型不同：**无 MCP、无 HTTP serve**。
因此 pi 侧治理 = 模型走平台网关（~/.pi/agent/models.json）+ `.pi/AGENTS.md` 治理上下文
+ 项目绑定的 Skills（.pi/skills/<name>/SKILL.md，Agent Skills 标准）+ `aic` CLI + `JW-Task:` 提交约定。
平台不中转会话；只发配置 + 靠 aic/审计观测 —— 单一治理平面。
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException

from app.core.security import Principal, decrypt_secret, hash_secret, new_token
from app.repositories import Repositories
from app.schemas.audit import RiskLevel
from app.schemas.token import AccessToken
from app.services import audit_service
from app.services.skill_render import to_skill_md

_MODELS_PATH = "~/.pi/agent/models.json"


async def _issue_pat(repos: Repositories, owner: str, name: str) -> str:
    token_id, secret, full = new_token()
    record = AccessToken(
        id=token_id, name=name, owner=owner, scopes=["*"],
        created_at=datetime.now(timezone.utc), last_used_at=None, revoked=False,
        secret_hash=hash_secret(secret),
    )
    await repos.tokens.add(record)
    return full


def _platform_api_url() -> str:
    from app.core.config import settings
    return f"http://localhost:8000{settings.api_v1_prefix}"


async def build_workspace(repos: Repositories, principal: Principal, project_id: str) -> dict:
    """生成项目级受治理 Pi 配置：models.json（网关）+ .pi/AGENTS.md + Skills + 一次性 PAT。"""
    project = await repos.projects.get(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project not found")

    pat = await _issue_pat(repos, principal.user, f"pi-{project.id}")

    # 模型走平台网关（openai-completions 兼容）；未配置则留空由开发者本地 provider 兜底
    gw = (await repos.settings.get()).model_gateway
    key = decrypt_secret(gw.api_key)
    models_json: dict = {}
    default_model = ""
    if gw.base_url and key and gw.chat_model:
        base = gw.base_url.rstrip("/")
        if not base.endswith("/v1"):
            base += "/v1"
        models_json = {
            "providers": {
                "jingwei-gateway": {
                    "baseUrl": base,
                    "api": "openai-completions",
                    "apiKey": key,
                    "compat": {"supportsDeveloperRole": False, "supportsReasoningEffort": False},
                    "models": [{"id": gw.chat_model}],
                }
            }
        }
        default_model = f"jingwei-gateway/{gw.chat_model}"

    # 项目绑定 Skills → SKILL.md（Agent Skills 标准，写入 .pi/skills/<name>/SKILL.md）
    skills_out: list[dict] = []
    skill_names: list[str] = []
    for sid in project.skill_ids:
        sk = await repos.skills.get(sid)
        if sk is None:
            continue
        name, content = to_skill_md(sk)
        skills_out.append({"path": f".pi/skills/{name}/SKILL.md", "content": content})
        skill_names.append(name)

    agents_md = _render_agents_md(project.name, default_model, skill_names)

    await audit_service.record(
        repos, source="web", user=principal.user, project=project.name,
        event_type="生成 Pi 工作区配置", risk=RiskLevel.mid,
        detail=f"project={project.id} · model={default_model or '本地默认'} · skills={len(skills_out)}",
    )

    return {
        "projectId": project.id,
        "projectName": project.name,
        "repoUrl": project.repo_url,
        "installCommand": "npm i -g --ignore-scripts @earendil-works/pi-coding-agent",
        "modelsPath": _MODELS_PATH,
        "modelsJson": models_json,
        "agentsMd": agents_md,
        "skills": skills_out,
        "model": default_model,
        "token": pat,
        "apiUrl": _platform_api_url(),
        "launchHint": (
            f"pi --provider jingwei-gateway --model {gw.chat_model}"
            if default_model else "pi"
        ),
    }


def _render_agents_md(project_name: str, model: str, skill_names: list[str]) -> str:
    skills_line = "、".join(skill_names) if skill_names else "（项目未绑定 Skills）"
    return "\n".join([
        f"# 精卫 FDE 平台 · 项目治理约定（{project_name}）",
        "",
        "本文件由平台生成，约束在本项目使用 Pi 时的行为。",
        "",
        "## 硬约束",
        "- **保护分支只读**：不得直接改 main / 保护分支；只产出 Diff / Patch / `ai/*` 临时分支 / PR-MR。",
        "- **提交关联任务**：提交信息带 `JW-Task: <任务ID>`，平台按此跨分支关联任务。",
        "- **受项目策略约束**：本项目已绑定环境包 / 沙箱 / Skills；命令与网络遵循沙箱白名单（默认离线）。",
        "- **敏感信息**：不记录/外泄密钥；日志不含代码全文。",
        "",
        "## 治理动作走平台 CLI（pi 无 MCP）",
        "- 提交任务：`aic task create -m \"...\" --type bugfix --branch main`",
        "- 建 PR/MR：`aic task pr <任务ID>`；克隆：`aic project clone <项目ID>`",
        "- 全动作经平台鉴权 + 审计（source=cli）。",
        "",
        "## 模型",
        f"- 走平台模型网关：`{model or '（网关未配置，使用本地 provider）'}`（配置见 `~/.pi/agent/models.json`）。",
        "",
        "## 本项目启用的 Skills",
        f"- {skills_line}（详见 `.pi/skills/`）。",
        "",
    ])
