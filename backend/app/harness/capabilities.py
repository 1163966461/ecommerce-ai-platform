"""能力探测层（Capability Probing）。

Harness 核心（state / graph / nodes / runner）不直接依赖 prompts、skills、mcp 三个可选模块，
统一通过本模块取用：

- 模块已实现且接口齐备 → 走该模块（提示词注册表 / 技能执行 / MCP 工具通道）；
- 模块缺失或接口不可用 → 自动降级到内置实现（toolbox），保证图在任何环境下都能端到端运行。

探测结果带缓存：单次进程内只探测一次，避免热路径反复 import。
"""

from __future__ import annotations

import importlib
import inspect
from typing import Any, Dict, List, Optional, Tuple

from app.harness import toolbox

_PROBE_CACHE: Dict[str, Any] = {}

# 三个可选模块对外必须提供的接口名（约定式软依赖）
_PROMPTS_ENTRY = "render_prompt"
_SKILLS_ENTRY = "run_skill"
_MCP_ENTRY = "call_tool"


def _probe(module_name: str, entry: str) -> Optional[Any]:
    """探测可选模块：存在且暴露约定入口时返回模块对象，否则 None。"""
    cache_key = f"{module_name}:{entry}"
    if cache_key in _PROBE_CACHE:
        return _PROBE_CACHE[cache_key]
    mod = None
    try:
        mod = importlib.import_module(module_name)
        if not hasattr(mod, entry):
            mod = None
    except Exception:  # 模块不存在 / 导入失败
        mod = None
    _PROBE_CACHE[cache_key] = mod
    return mod


def reset_probes() -> None:
    """清空探测缓存（测试或热装载场景使用）。"""
    _PROBE_CACHE.clear()


def prompts_module() -> Optional[Any]:
    return _probe("app.prompts", _PROMPTS_ENTRY)


def skills_module() -> Optional[Any]:
    return _probe("app.skills", _SKILLS_ENTRY)


def mcp_module() -> Optional[Any]:
    return _probe("app.mcp", _MCP_ENTRY)


def capability_report() -> Dict[str, bool]:
    """当前进程内三个可选模块的可用状态（供 /api/agents/graph 等接口展示）。"""
    return {
        "prompts": prompts_module() is not None,
        "skills": skills_module() is not None,
        "mcp": mcp_module() is not None,
    }


# ---------- 提示词 ----------


def render_prompt(name: str, **variables: Any) -> Optional[Tuple[str, str]]:
    """渲染提示词，返回 (system, user)；注册表不可用或模板不存在时返回 None。"""
    mod = prompts_module()
    if mod is None:
        return None
    try:
        rendered = mod.render_prompt(name, **variables)
    except Exception:
        return None
    if isinstance(rendered, dict):
        system = rendered.get("system")
        user = rendered.get("user")
        if system is None and user is None:
            return None
        return (system or "", user or "")
    if isinstance(rendered, (tuple, list)) and len(rendered) == 2:
        return (rendered[0] or "", rendered[1] or "")
    return None


# ---------- 技能 ----------


def call_skill(
    name: str, payload: Dict[str, Any], context: Optional[Dict[str, Any]] = None
) -> Optional[Dict[str, Any]]:
    """调用技能；技能模块不可用或技能不存在时返回 None（由调用方走内置实现）。"""
    mod = skills_module()
    if mod is None:
        return None
    try:
        result = mod.run_skill(name, payload, context or {})
    except Exception:
        return None
    return result if isinstance(result, dict) else None


def has_skill(name: str) -> bool:
    mod = skills_module()
    if mod is None:
        return False
    try:
        names: List[str] = list(mod.list_skills())
    except Exception:
        return False
    return name in names


# ---------- 工具（优先 MCP 通道，其次内置 toolbox） ----------


def _accepts_context(func: Any) -> bool:
    """判断可选模块的 call_tool 是否接受第三个 context 参数（约定式软依赖）。"""
    try:
        params = list(inspect.signature(func).parameters.values())
    except (TypeError, ValueError):
        return False
    if any(p.kind == p.VAR_POSITIONAL for p in params):
        return True
    positional = [
        p for p in params if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
    ]
    return len(positional) >= 3


def call_tool(
    name: str,
    payload: Optional[Dict[str, Any]] = None,
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """执行工具：MCP 已注册该工具时走 MCP 通道，否则回退内置 toolbox 实现。

    平台上下文（当前商品 / 候选池）会传给 MCP 通道，保证两条通道行为一致。
    """
    payload = payload or {}
    context = context or {}
    mod = mcp_module()
    if mod is not None:
        try:
            if _accepts_context(mod.call_tool):
                result = mod.call_tool(name, payload, context)
            else:
                result = mod.call_tool(name, payload)
        except Exception:
            result = None
        if isinstance(result, dict) and result.get("_mcp_missing") is not True:
            return {**result, "_channel": "mcp"}
    result = toolbox.execute_tool(name, payload, context)
    return {**result, "_channel": "local"}


def tool_meta_list() -> List[Dict[str, Any]]:
    """工具元数据：优先取 MCP 服务器暴露的工具，其次内置 toolbox（顺序稳定）。"""
    mod = mcp_module()
    if mod is not None:
        try:
            tools = mod.list_tool_meta()
        except Exception:
            tools = None
        if tools:
            return list(tools)
    return [
        {
            "name": name,
            "description": spec.get("description", ""),
            "parameters": spec.get("parameters", {}),
            "server": "builtin",
        }
        for name, spec in sorted(toolbox.TOOL_SPECS.items())
    ]


def public_view(data: Any) -> Any:
    """剥离内部标记字段（以 `_` 开头），得到可对外展示 / 存入状态的纯净数据。"""
    if isinstance(data, dict):
        return {
            k: public_view(v) for k, v in data.items() if not str(k).startswith("_")
        }
    if isinstance(data, list):
        return [public_view(i) for i in data]
    return data
