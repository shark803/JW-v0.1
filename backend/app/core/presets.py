"""项目按技术栈的默认最佳实践预置（Skills）。

新建项目时若未显式指定 skills，按向导所选语言给一组默认启用的 Skill（+ 通用基线），
用户可在项目配置页增删。栈默认写在此处（后续可做成后台可管理模板）。
"""

from __future__ import annotations

# 通用基线：任何栈都建议启用
_BASELINE = ["skill_code_review", "skill_pr_description", "skill_secure_coding"]

# 向导语言 → 该栈默认 Skill（不含基线）
_BY_LANGUAGE: dict[str, list[str]] = {
    "java": ["skill_java_spring_bugfix", "skill_junit_unittest"],
    "python": ["skill_py_bugfix", "skill_pytest_unittest", "skill_fastapi_endpoint"],
    "node": ["skill_vue_component", "skill_vitest_unittest", "skill_frontend_review"],
    "vue": ["skill_vue_component", "skill_vitest_unittest", "skill_frontend_review"],
}


def default_skill_ids(language: str | None) -> list[str]:
    """按栈返回默认启用的 Skill ID（栈专属 + 通用基线，去重保序）。"""
    stack = _BY_LANGUAGE.get((language or "").lower(), [])
    seen: dict[str, None] = {}
    for sid in [*stack, *_BASELINE]:
        seen.setdefault(sid, None)
    return list(seen.keys())
