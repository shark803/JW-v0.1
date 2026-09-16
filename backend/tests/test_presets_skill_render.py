"""presets + skill_render 单元测试。"""

from __future__ import annotations

from datetime import datetime, timezone

from app.core.presets import default_skill_ids
from app.schemas.skill import SkillDetail, SkillLifecycle, SkillSecurity, SkillSource
from app.schemas.audit import RiskLevel
from app.services.skill_render import normalize_name, to_skill_md


def test_default_skill_ids_by_stack() -> None:
    assert default_skill_ids("python")[:3] == ["skill_py_bugfix", "skill_pytest_unittest", "skill_fastapi_endpoint"]
    assert "skill_code_review" in default_skill_ids("python")  # 通用基线
    assert default_skill_ids("java")[0] == "skill_java_spring_bugfix"
    assert "skill_vue_component" in default_skill_ids("node")
    # 未知/空栈仅基线
    assert default_skill_ids(None) == ["skill_code_review", "skill_pr_description", "skill_secure_coding"]
    assert default_skill_ids("rust") == default_skill_ids(None)


def test_normalize_name() -> None:
    assert normalize_name("Java-Spring Bugfix!!") == "java-spring-bugfix"
    assert normalize_name("--x--y--") == "x-y"
    assert len(normalize_name("a" * 100)) <= 64


def test_to_skill_md_frontmatter() -> None:
    sk = SkillDetail(
        id="skill_x", name="python-bugfix", type="coding-agent-skill", language="python",
        version="1.0.0", status=SkillLifecycle.published, risk=RiskLevel.high, used_by_projects=0,
        source=SkillSource.builtin, framework="", description="修 bug。Use when fixing.",
        required_tools=["git"], required_context=["current_file"],
        default_commands={"test": "pytest -q"}, output_contract=["code_diff"],
        security=SkillSecurity(allow_network=False, require_human_approval=True),
        created_at=datetime(2026, 7, 1, tzinfo=timezone.utc),
    )
    dirname, content = to_skill_md(sk)
    assert dirname == "python-bugfix"
    assert content.startswith("---")
    assert "name: python-bugfix" in content
    assert "jw_skill_id: skill_x" in content
    assert "pytest -q" in content
    assert "JW-Task" in content  # 治理约定
