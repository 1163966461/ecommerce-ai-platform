"""技能注册表（Skill Registry）。

把技能按名字登记，供 Harness 能力探测层按 ``AgentSpec.skill`` 取用：

- ``register`` / ``get`` / ``has`` / ``names``：注册与检索；
- ``list_meta``：元数据列举（供 ``/api/system/skills`` 展示）；
- ``run``：统一执行入口，返回 ``SkillResult.to_dict()`` 结构。

纯本地实现，不依赖网络与大模型。
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

from app.skills.base import Skill, SkillResult


class SkillRegistry:
    """技能注册表。"""

    def __init__(self) -> None:
        self._skills: Dict[str, Skill] = {}

    # ---------- 注册 ----------

    def register(self, skill: Skill, *, replace: bool = False) -> Skill:
        name = getattr(skill, "name", "")
        if not name:
            raise ValueError("技能必须声明 name")
        if name in self._skills and not replace:
            return self._skills[name]
        self._skills[name] = skill
        return skill

    def register_many(self, skills: Iterable[Skill]) -> None:
        for skill in skills:
            self.register(skill)

    # ---------- 检索 ----------

    def get(self, name: str) -> Skill:
        skill = self._skills.get(name)
        if skill is None:
            raise KeyError(f"未注册的技能: {name}")
        return skill

    def has(self, name: str) -> bool:
        return name in self._skills

    def names(self) -> List[str]:
        return sorted(self._skills)

    def list_meta(self) -> List[Dict[str, Any]]:
        return [self._skills[n].meta() for n in self.names()]

    # ---------- 执行 ----------

    def run(
        self,
        name: str,
        payload: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """执行技能，返回统一结构；技能不存在时抛 KeyError（由调用方降级）。"""
        result: SkillResult = self.get(name).run(payload or {}, context or {})
        return result.to_dict()

    def stats(self) -> Dict[str, Any]:
        return {
            "skills": len(self._skills),
            "names": self.names(),
            "llmEnabled": sorted(
                n for n, s in self._skills.items() if getattr(s, "enable_llm", False)
            ),
        }


__all__ = ["SkillRegistry"]
