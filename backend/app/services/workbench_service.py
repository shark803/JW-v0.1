"""工作台服务：代码问答（受治理 + 审计）。Web / OpenCode / CLI 共用。"""

from __future__ import annotations

from app.core.security import Principal
from app.repositories import Repositories
from app.schemas.audit import RiskLevel
from app.schemas.workbench import (
    AskRequest,
    AskResponse,
    CodeCitation,
    DocCitation,
    RelatedFile,
)
from app.services import audit_service, gateway_service
from app.services.gateway_service import GatewayError

_SOURCE_LABEL = {
    "repo": "当前仓库",
    "readme": "README/文档",
    "test": "测试代码",
    "ci_log": "最近 CI 日志",
    "specific_files": "指定文件",
}

_SYSTEM_PROMPT = (
    "你是企业内网 AI Coding 平台的代码助手。基于用户给出的上下文来源与项目，"
    "用简洁中文回答代码问题；若信息不足，说明还需要哪些上下文。不要编造不存在的文件路径。"
)

# 按任务类型切 system 提示（统一开发工作区：问答 / 生成文档 / 生成改代码）
_SYSTEM_BY_TYPE = {
    "code_qa": _SYSTEM_PROMPT,
    "code_explain": _SYSTEM_PROMPT,
    "doc_qa": _SYSTEM_PROMPT,
    "doc_gen": (
        "你是企业内网 AI Coding 平台的文档助手。基于给定项目与当前文件，产出结构清晰的中文 Markdown 文档"
        "（含标题/小节/必要代码块）。只输出 Markdown 文档本身。"
    ),
    "codegen": (
        "你是企业内网 AI Coding 平台的代码修改助手。根据需求修改「当前文件」。"
        "**只输出该文件修改后的完整新内容**（纯代码，不要解释、不要 Markdown 围栏）。"
    ),
    "bugfix": (
        "你是企业内网 AI Coding 平台的代码修改助手。定位并修复「当前文件」中的问题。"
        "**只输出该文件修改后的完整新内容**（纯代码，不要解释、不要 Markdown 围栏）。"
    ),
    "unittest": (
        "你是企业内网 AI Coding 平台的测试助手。为「当前文件」生成单元测试。"
        "**只输出测试文件的完整代码**（纯代码，不要解释、不要 Markdown 围栏）。"
    ),
}

_MAX_FILE_CHARS = 12000  # 当前文件注入上下文的截断上限


async def _project_name(repos: Repositories, project_id: str) -> str:
    project = await repos.projects.get(project_id)
    return project.name if project else project_id


def _demo_answer(req: AskRequest, sources: str, kb_note: str, notice: str) -> str:
    return (
        f"针对你的问题「{req.question}」，已基于 {sources}{kb_note} 检索到相关上下文。\n\n"
        "幂等控制位于 IdempotentService：以请求 key 查询既有记录，命中且未过期则直接返回"
        "原结果，避免重复创建订单。PaymentService.create 在调用 doCreate 前会先做该判断。\n\n"
        f"（提示：{notice}，以上为演示回答。）"
    )


async def ask(
    repos: Repositories,
    principal: Principal,
    req: AskRequest,
    source: str,
) -> AskResponse:
    """代码问答（PRD §7.1 / §7.2）。已配置模型网关则真实调用，否则回退演示回答。"""
    sources = "、".join(_SOURCE_LABEL.get(s, s) for s in req.context_sources) or "当前仓库"
    kb_note = f"，并结合知识库集合 {', '.join(req.collections)}" if req.collections else ""
    project_name = await _project_name(repos, req.project_id)

    # 优先真实调用网关；未配置/失败则回退演示（并如实记录回退原因，避免误判「没连上」）
    via = "demo"
    model = ""
    notice = ""
    try:
        file_note = ""
        if req.current_file and req.current_file.path:
            body = req.current_file.content[:_MAX_FILE_CHARS]
            file_note = f"\n\n当前文件：{req.current_file.path}\n```\n{body}\n```"
        user_prompt = (
            f"项目：{project_name}\n分支：{req.branch}\n"
            f"上下文来源：{sources}{kb_note}{file_note}\n\n需求：{req.question}"
        )
        system = _SYSTEM_BY_TYPE.get(req.task_type, _SYSTEM_PROMPT)
        # 生成类给更大输出预算（推理模型需要空间产出正文）
        max_tokens = 4096 if req.task_type in ("codegen", "bugfix", "unittest", "doc_gen") else 1500
        answer = await gateway_service.chat(
            repos,
            [{"role": "user", "content": user_prompt}],
            system=system,
            max_tokens=max_tokens,
        )
        via = "gateway"
        model = (await repos.settings.get()).model_gateway.chat_model
        if not answer.strip():
            # 网关连通但返回空内容（如 max_tokens 过小 / reasoner 仅产出推理）
            via = "demo"
            model = ""
            notice = "模型网关返回了空内容"
            answer = _demo_answer(req, sources, kb_note, notice)
    except GatewayError as e:
        # 区分「未配置」与「配置了但调用失败」，如实提示
        notice = "模型网关未配置" if e.status_code == 400 else f"模型网关调用失败（{e.message}）"
        answer = _demo_answer(req, sources, kb_note, notice)

    # 真实模式下不再附带演示用的固定代码引用（真实检索需代码索引，属后续能力）
    if via == "gateway":
        code_citations: list[CodeCitation] = []
        doc_citations: list[DocCitation] = []
        related_files: list[RelatedFile] = []
    else:
        code_citations = [
            CodeCitation(path="src/main/java/PaymentService.java", line_start=42, line_end=89, reason="包含 create 主流程与幂等判断调用", permission="allowed"),
            CodeCitation(path="src/main/java/IdempotentService.java", line_start=27, line_end=61, reason="幂等记录查询与过期判断实现", permission="allowed"),
        ]
        doc_citations = (
            [DocCitation(title="支付接口文档", section="幂等设计", url="https://docs.local/payment-api#idempotent", updated_at="2026-05-18")]
            if req.collections
            else []
        )
        related_files = [
            RelatedFile(path="src/main/java/PaymentService.java", line_range="42-89", reason="命中关键词「幂等」", permission="allowed"),
            RelatedFile(path="src/main/java/IdempotentService.java", line_range="27-61", reason="符号检索命中 IdempotentService", permission="allowed"),
            RelatedFile(path="config/prod/secret.yaml", line_range="—", reason="敏感目录，已按权限过滤", permission="filtered"),
        ]

    detail = f"{req.task_type} · {req.question[:40]} · via {via}"
    if req.collections:
        detail += f" · 知识库 {len(req.collections)} 个集合"
    await audit_service.record(
        repos,
        source=source,
        user=principal.user,
        project=project_name,
        event_type="代码问答",
        risk=RiskLevel.low,
        detail=detail,
    )

    return AskResponse(
        answer=answer,
        code_citations=code_citations,
        doc_citations=doc_citations,
        related_files=related_files,
        via=via,
        model=model,
        notice=notice,
    )

