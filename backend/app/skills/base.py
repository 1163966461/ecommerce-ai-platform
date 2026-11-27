"""技能基类与结果结构。

技能（Skill）= **一段可独立调用、可复用的领域能力**。设计约定：

- ``compute()`` 负责确定性计算，**复用 ``app.harness.toolbox`` 的领域工具**，
  不在技能里重复实现算法；
- ``run()`` 在确定性结果之上，若配置了大模型 Key，则用 ``app.prompts``
  取对应提示词做一次「结论润色」，润色失败不影响主结果（``source`` 仍为 ``skill``）；
- 返回统一的 :class:`SkillResult`，与 Harness 节点期望的
  ``{"data", "summary", "source", "skill", "tools"}`` 结构对齐。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class SkillResult:
    """技能输出：结构化数据 + 一句话结论 + 来源与用到的工具。"""

    data: Dict[str, Any] = field(default_factory=dict)
    summary: str = ""
    source: str = "skill"  # skill | llm
    skill: str = ""
    tools: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "data": self.data,
            "summary": self.summary,
            "source": self.source,
            "skill": self.skill,
            "tools": list(self.tools),
        }


def upstream_of(payload: Dict[str, Any], key: str) -> Dict[str, Any]:
    """取上游 Agent 的产出数据。

    Harness 的 payload 用 ``upstream`` 承载上游数据，键可能是
    ``"outputs.interest"`` 或 ``"interest"``，两种都兼容。
    """
    upstream = payload.get("upstream") or {}
    for candidate in (f"outputs.{key}", key):
        value = upstream.get(candidate)
        if isinstance(value, dict) and value:
            return value
    return {}


def product_of(payload: Dict[str, Any]) -> Dict[str, Any]:
    """取商品快照（上下文里注入的当前商品）。"""
    return dict(payload.get("product") or {})


def budget_of(payload: Dict[str, Any]) -> float:
    return float(payload.get("budget") or 0)


def prompt_vars_product(payload: Dict[str, Any]) -> Dict[str, Any]:
    """提示词通用变量：商品 / 类目 / 目标 / 预算。"""
    product = product_of(payload)
    return {
        "product": product.get("name") or product.get("id") or "推广商品",
        "category": product.get("category") or "通用类目",
        "goal": payload.get("goal") or "conversion",
        "budget": budget_of(payload) or 1000.0,
    }


class Skill:
    """技能基类：子类实现 ``compute``，并按需声明归属提示词与工具。"""

    name: str = ""
    description: str = ""
    role: str = ""
    prompt: str = ""  # app.prompts 中的模板名（用于结论润色）
    tools: Tuple[str, ...] = ()
    enable_llm: bool = True  # 是否允许用大模型润色结论

    # ---------- 子类实现 ----------

    def compute(self, payload: Dict[str, Any], context: Dict[str, Any]) -> SkillResult:
        raise NotImplementedError

    def prompt_variables(
        self, result: SkillResult, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """渲染提示词所需的变量（子类按模板需要覆写）。"""
        return prompt_vars_product(payload)

    # ---------- 对外入口 ----------

    def run(
        self,
        payload: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> SkillResult:
        payload = payload or {}
        context = context or {}
        result = self.compute(payload, context)
        result.skill = self.name
        if not result.tools:
            result.tools = list(self.tools)
        polished = self._polish(result, payload)
        if polished:
            result.summary = polished
            result.source = "llm"
        return result

    # ---------- 结论润色（可选，失败即忽略） ----------

    def _polish(self, result: SkillResult, payload: Dict[str, Any]) -> str:
        if not self.enable_llm or not self.prompt:
            return ""
        try:
            from app.services.llm import chat_glm, is_llm_enabled

            if not is_llm_enabled():
                return ""
            from app.prompts import render_prompt

            rendered = render_prompt(
                self.prompt, **self.prompt_variables(result, payload)
            )
            out = chat_glm(
                [
                    {"role": "system", "content": rendered["system"]},
                    {"role": "user", "content": rendered["user"]},
                ],
                temperature=rendered.get("temperature") or 0.4,
                max_tokens=rendered.get("maxTokens") or 300,
            )
        except Exception:  # 提示词缺失 / 网络失败 / 未装依赖都不影响主结果
            return ""
        if not isinstance(out, dict):
            return ""
        return (out.get("content") or "").strip()

    def meta(self) -> Dict[str, Any]:
        """技能元数据（供 /api/system/skills 展示）。"""
        return {
            "name": self.name,
            "description": self.description,
            "role": self.role,
            "prompt": self.prompt,
            "tools": list(self.tools),
            "llmEnabled": bool(self.enable_llm),
        }


__all__ = [
    "Skill",
    "SkillResult",
    "upstream_of",
    "product_of",
    "budget_of",
    "prompt_vars_product",
]
