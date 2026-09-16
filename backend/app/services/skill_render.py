"""Skill → SKILL.md 渲染（Agent Skills 标准）。

pi（`.pi/skills/<name>/SKILL.md`）与 OpenCode（`.agents/skills/`）均可消费，作为统一的「最佳实践」载体。
frontmatter：name（小写/连字符/≤64）、description（≤1024）；正文含用途/命令/输出契约/安全约束。
"""

from __future__ import annotations

import re

from app.schemas.skill import SkillDetail


def normalize_name(name: str) -> str:
    """规范化为 Agent Skills 合法 name：小写、a-z0-9-、无首尾/连续连字符、≤64。"""
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    return (slug or "skill")[:64].strip("-")


def to_skill_md(skill: SkillDetail) -> tuple[str, str]:
    """返回 (目录名, SKILL.md 内容)。"""
    name = normalize_name(skill.name)
    desc = (skill.description or skill.name).replace("\n", " ")[:1024]
    lines = [
        "---",
        f"name: {name}",
        f"description: {desc}",
        "metadata:",
        f"  jw_skill_id: {skill.id}",
        f"  language: {skill.language}",
        f"  framework: {skill.framework or 'common'}",
        f"  risk: {getattr(skill.risk, 'value', skill.risk)}",
        "---",
        "",
        f"# {skill.name}",
        "",
        skill.description or "",
        "",
    ]
    if skill.default_commands:
        lines.append("## 建议命令")
        for k, v in skill.default_commands.items():
            lines.append(f"- **{k}**: `{v}`")
        lines.append("")
    if skill.required_context:
        lines.append("## 所需上下文")
        lines.append("、".join(skill.required_context))
        lines.append("")
    if skill.output_contract:
        lines.append("## 输出契约")
        for item in skill.output_contract:
            lines.append(f"- {item}")
        lines.append("")
    lines += [
        "## 治理与安全约束",
        f"- 网络：{'允许' if skill.security.allow_network else '禁止（离线）'}",
        f"- 人工确认：{'需要' if skill.security.require_human_approval else '不强制'}",
        "- 保护分支只读：AI 仅产出 Diff / Patch / ai/* 临时分支 / PR-MR。",
        "- 提交信息带 `JW-Task: <任务ID>` 以关联平台任务。",
        "",
    ]
    return name, "\n".join(lines)
