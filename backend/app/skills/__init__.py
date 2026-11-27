"""技能模块（Skill Module）。

把投放领域的四项核心能力封装成**可独立调用**的技能，并与 Harness 的
四个 Agent 节点一一对应：

==============  =============  ==============================
技能名           对应 Agent     核心能力
==============  =============  ==============================
audience_analysis   interest   受众建模 + 类目基准
creative_generation creative   多角度创意 + 预估点击率
product_selection   selection  候选池打分排序 + ROI 预估
bid_optimization    bidding    oCPM 出价 + 预算分阶段
==============  =============  ==============================

约定：Harness 能力探测层通过本模块暴露的 ``run_skill`` / ``list_skills`` 取用，
签名与行为需保持稳定。

.. code-block:: python

    from app.skills import run_skill, list_skills, get_skill

    list_skills()                                   # -> ["audience_analysis", ...]
    run_skill("audience_analysis", {"product": {...}}, {"catalog": [...]})
    get_skill("bid_optimization").meta()
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.skills.base import Skill, SkillResult, upstream_of
from app.skills.builtin import SKILL_INSTANCES, default_skill_map
from app.skills.registry import SkillRegistry

# 全局注册表：导入即登记四个内置技能（纯本地、无副作用）
SKILLS: SkillRegistry = SkillRegistry()
SKILLS.register_many(SKILL_INSTANCES)


# ---------- 执行 ----------


def run_skill(
    name: str,
    payload: Optional[Dict[str, Any]] = None,
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """执行技能，返回 ``{data, summary, source, skill, tools}``。

    这是 Harness 能力探测层约定的入口名，**签名与行为需保持稳定**。
    技能不存在或执行异常时抛异常，由调用方回退到内置实现。
    """
    return SKILLS.run(name, payload, context)


def get_skill(name: str) -> Skill:
    return SKILLS.get(name)


# ---------- 列举 ----------


def list_skills() -> List[str]:
    """全部技能名（Harness 探测 ``has_skill`` 依赖本函数）。"""
    return SKILLS.names()


def list_skill_meta() -> List[Dict[str, Any]]:
    """技能元数据列表（供 /api/system/skills 展示）。"""
    return SKILLS.list_meta()


def skill_names_for_agents() -> Dict[str, str]:
    """技能名 -> 归属 Agent key 的映射（供拓扑展示）。"""
    from app.harness.registry import AGENT_SPECS

    return {spec.skill: spec.key for spec in AGENT_SPECS}


def skill_stats() -> Dict[str, Any]:
    return SKILLS.stats()


__all__ = [
    "SKILLS",
    "Skill",
    "SkillRegistry",
    "SkillResult",
    "SKILL_INSTANCES",
    "default_skill_map",
    "run_skill",
    "get_skill",
    "list_skills",
    "list_skill_meta",
    "skill_names_for_agents",
    "skill_stats",
    "upstream_of",
]
