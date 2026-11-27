"""提示词模块（Prompt Module）。

对外提供「版本化提示词注册表」与「工具 schema」两件事，是 Harness 三个可选模块之一：

- 业务调用点（购物助手 / 评价分析 / 一键推广）统一经本模块取用提示词，
  不再在业务代码里散落字符串常量；
- Harness 通过 ``app.harness.capabilities`` 探测本模块暴露的 ``render_prompt``
  入口（约定式软依赖），用于给四大 Agent 节点补提示词。

常用接口：

.. code-block:: python

    from app.prompts import render_prompt, render_system, render_user, get_tool

    render_prompt("ad_center.interest", product="无线耳机", category="数码配件",
                  goal="conversion", budget=5000)
    render_system("shopping_assistant.system")          # -> str
    render_user("review_analysis.user", reviews="...")  # -> str
    get_tool("get_products")                            # -> OpenAI 工具 schema
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.prompts.registry import PromptRegistry, PromptTemplate, render_text
from app.prompts.templates import ALL_TEMPLATES, build_registry
from app.prompts.tools import (
    TOOL_DEFINITIONS,
    get_tool,
    tool_meta,
    tool_names,
)

# 全局注册表：进程内单例，导入即完成内置模板登记（纯本地、无副作用）
PROMPTS: PromptRegistry = build_registry()


# ---------- 注册 / 取用 ----------


def register_prompt(
    template: PromptTemplate, *, make_current: bool = True, replace: bool = False
) -> PromptTemplate:
    """向全局注册表登记一条模板（供扩展模块 / 测试使用）。"""
    return PROMPTS.register(template, make_current=make_current, replace=replace)


def get_template(name: str, version: Optional[str] = None) -> PromptTemplate:
    """按名取模板对象。"""
    return PROMPTS.get(name, version)


def render_prompt(
    name: str, *, version: Optional[str] = None, **variables: Any
) -> Dict[str, Any]:
    """渲染模板，返回 ``{name, version, kind, system, user, missing, ...}``。

    这是 Harness 能力探测层约定的入口名，**签名与行为需保持稳定**。
    """
    return PROMPTS.render(name, version, **variables)


def render_system(
    name: str, *, version: Optional[str] = None, default: str = "", **variables: Any
) -> str:
    """仅渲染 system 段；模板不存在时返回 ``default``（不抛异常）。"""
    try:
        return render_prompt(name, version=version, **variables)["system"]
    except KeyError:
        return default


def render_user(
    name: str, *, version: Optional[str] = None, default: str = "", **variables: Any
) -> str:
    """仅渲染 user 段；模板不存在时返回 ``default``（不抛异常）。"""
    try:
        return render_prompt(name, version=version, **variables)["user"]
    except KeyError:
        return default


# ---------- 列举 / 统计 ----------


def list_prompts(module: Optional[str] = None) -> List[Dict[str, Any]]:
    """列出全部模板元数据（含可用版本与当前版本），可按模块过滤。"""
    return PROMPTS.list(module)


def prompt_names() -> List[str]:
    return PROMPTS.names()


def prompt_versions(name: str) -> List[str]:
    return PROMPTS.versions(name)


def prompt_modules() -> List[str]:
    return PROMPTS.modules()


def prompt_stats() -> Dict[str, Any]:
    return PROMPTS.stats()


__all__ = [
    "PROMPTS",
    "PromptRegistry",
    "PromptTemplate",
    "ALL_TEMPLATES",
    "TOOL_DEFINITIONS",
    "register_prompt",
    "get_template",
    "render_prompt",
    "render_system",
    "render_user",
    "list_prompts",
    "prompt_names",
    "prompt_versions",
    "prompt_modules",
    "prompt_stats",
    "get_tool",
    "tool_names",
    "tool_meta",
    "render_text",
]
