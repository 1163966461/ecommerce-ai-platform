"""系统能力接口（只读）。

暴露 Harness 与三个可选模块（prompts / skills / mcp）的注册表状态，便于前端
与运维自查「能力是否真的接上了」：

    GET /api/system/capabilities  可选模块可用状态 + 各模块统计
    GET /api/system/prompts       提示词注册表（模板 / 版本 / 变量），可按模块过滤
    GET /api/system/tools         工具元数据（MCP 优先，回退内置 toolbox）
    GET /api/system/skills        技能注册表（元数据 + 技能到 Agent 的映射）

这些接口只读、不依赖数据库，也不触发任何编排执行。
"""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Query

from app.harness.capabilities import capability_report, tool_meta_list
from app.prompts import list_prompts, prompt_stats
from app.skills import list_skill_meta, skill_names_for_agents, skill_stats

router = APIRouter(prefix="/api/system", tags=["system"])


def _mcp_view() -> Dict[str, Any]:
    """MCP 模块统计；模块异常时降级为 error 说明，不影响其他能力展示。"""
    try:
        from app.mcp import protocol_version, stats as mcp_stats

        return {"protocolVersion": protocol_version(), **mcp_stats()}
    except Exception as exc:  # pragma: no cover - 防御性兜底
        return {"available": False, "error": f"{type(exc).__name__}: {exc}"}


@router.get("/capabilities")
def system_capabilities():
    """三个可选模块的可用状态与统计口径。"""
    return {
        "success": True,
        "data": {
            "capabilities": capability_report(),
            "prompts": prompt_stats(),
            "skills": skill_stats(),
            "mcp": _mcp_view(),
        },
    }


@router.get("/prompts")
def system_prompts(
    module: Optional[str] = Query(None, description="按模块过滤，如 ad_center"),
):
    """提示词注册表：模板名、模块、可用版本与当前版本。"""
    return {
        "success": True,
        "data": {
            "stats": prompt_stats(),
            "templates": list_prompts(module),
        },
    }


@router.get("/tools")
def system_tools():
    """工具元数据（name / description / parameters / server）。"""
    tools = tool_meta_list()
    return {"success": True, "data": {"count": len(tools), "tools": tools}}


@router.get("/skills")
def system_skills():
    """技能注册表元数据与技能到 Agent 的映射。"""
    return {
        "success": True,
        "data": {
            "stats": skill_stats(),
            "skills": list_skill_meta(),
            "agentMapping": skill_names_for_agents(),
        },
    }
