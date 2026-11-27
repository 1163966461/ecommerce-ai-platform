"""LangGraph 状态图构建与拓扑描述。

图结构（supervisor 模式）：
    __start__ -> supervisor
    supervisor --条件边--> {interest_agent, creative_agent, selection_agent, bidding_agent, __end__}
    每个 Agent 节点 --普通边--> supervisor（形成调度环，支持优化回路多轮执行）

`graph_topology()` 输出图的静态描述（节点 / 边 / 工具 / 能力），
供 API 层返回给前端做编排可视化，避免前端硬编码图结构。
"""

from __future__ import annotations

import functools
from typing import Any, Dict, List

from app.harness.capabilities import capability_report, mcp_module, tool_meta_list
from app.harness.nodes import AGENT_NODE_FUNCS, route_supervisor, supervisor_node
from app.harness.registry import (
    AGENT_BY_KEY,
    AGENT_SPECS,
    DEFAULT_MAX_STEPS,
    DEFAULT_MODE,
    END,
    MODE_PLANS,
    SUPERVISOR_NODE,
    node_name,
)
from app.harness.state import OrchestrationState

try:  # pragma: no cover - 依赖缺失时由 runner 走内置执行器
    import langgraph
    from langgraph.graph import END as LG_END
    from langgraph.graph import START as LG_START
    from langgraph.graph import StateGraph

    LANGGRAPH_AVAILABLE = True
    LANGGRAPH_ERROR = ""
except Exception as e:  # pragma: no cover
    LANGGRAPH_AVAILABLE = False
    LANGGRAPH_ERROR = f"{type(e).__name__}: {e}"
    StateGraph = None  # type: ignore
    LG_START = ""
    LG_END = ""

# 保证内置 END 常量与 LangGraph 结束标记一致（不依赖其导入成功）
if LANGGRAPH_AVAILABLE:
    assert LG_END == END, "LangGraph 结束标记与 Harness 常量不一致"


def langgraph_version() -> str:
    """LangGraph 版本号（未安装时返回空串）。"""
    try:
        from importlib.metadata import version

        return version("langgraph")
    except Exception:
        return ""


def build_graph():
    """构建并编译 LangGraph 状态图（依赖缺失时抛 RuntimeError）。"""
    if not LANGGRAPH_AVAILABLE:
        raise RuntimeError(f"langgraph 不可用: {LANGGRAPH_ERROR}")

    builder = StateGraph(OrchestrationState)
    builder.add_node(SUPERVISOR_NODE, supervisor_node)
    for key, fn in AGENT_NODE_FUNCS.items():
        builder.add_node(node_name(key), fn)

    builder.add_edge(LG_START, SUPERVISOR_NODE)
    targets: List[str] = [node_name(k) for k in AGENT_NODE_FUNCS] + [LG_END]
    builder.add_conditional_edges(SUPERVISOR_NODE, route_supervisor, targets)
    for spec in AGENT_SPECS:
        builder.add_edge(spec.node, SUPERVISOR_NODE)
    return builder.compile()


@functools.lru_cache(maxsize=1)
def get_graph():
    """编译后的图（进程内缓存，图本身无状态，可并发复用）。"""
    return build_graph()


def graph_topology() -> Dict[str, Any]:
    """图的静态拓扑描述（供 API / 前端展示）。"""
    nodes: List[Dict[str, Any]] = [
        {
            "node": SUPERVISOR_NODE,
            "kind": "supervisor",
            "name": "编排调度器",
            "description": "生成执行计划、按 supervisor 模式逐节点派发、维护护栏与优化回路",
            "role": "orchestrator",
        }
    ]
    for spec in AGENT_SPECS:
        item = spec.public()
        item["kind"] = "agent"
        nodes.append(item)

    edges: List[Dict[str, Any]] = [
        {
            "from": LG_START or "__start__",
            "to": SUPERVISOR_NODE,
            "kind": "entry",
            "label": "入口",
        }
    ]
    for spec in AGENT_SPECS:
        edges.append(
            {
                "from": SUPERVISOR_NODE,
                "to": spec.node,
                "kind": "conditional",
                "label": spec.name,
            }
        )
        edges.append(
            {
                "from": spec.node,
                "to": SUPERVISOR_NODE,
                "kind": "loop",
                "label": "回到调度器",
            }
        )
    edges.append(
        {
            "from": SUPERVISOR_NODE,
            "to": AGENT_BY_KEY["creative"].node,
            "kind": "conditional",
            "label": "优化回路",
        }
    )
    edges.append(
        {"from": SUPERVISOR_NODE, "to": END, "kind": "conditional", "label": "结束"}
    )

    return {
        "engine": "langgraph",
        "engineAvailable": LANGGRAPH_AVAILABLE,
        "engineVersion": langgraph_version(),
        "engineError": LANGGRAPH_ERROR,
        "pattern": "supervisor",
        "entry": SUPERVISOR_NODE,
        "end": END,
        "executionOrder": [s.key for s in AGENT_SPECS],
        "defaultMode": DEFAULT_MODE,
        "modes": {k: list(v) for k, v in MODE_PLANS.items()},
        "maxSteps": DEFAULT_MAX_STEPS,
        "nodes": nodes,
        "edges": edges,
        "capabilities": capability_report(),
        "tools": tool_meta_list(),
        "mcp": _mcp_topology(),
    }


def _mcp_topology() -> Dict[str, Any]:
    """MCP 工具通道的静态描述（内置服务器 / 外部服务器 / 工具 / 工具节点）。"""
    mod = mcp_module()
    fallback: Dict[str, Any] = {
        "available": False,
        "protocolVersion": "",
        "servers": [],
        "tools": tool_meta_list(),
        "toolNode": {"name": "", "available": False, "toolCount": 0, "error": ""},
        "error": "app.mcp 不可用",
    }
    if mod is None:
        return fallback
    try:
        return {
            "available": True,
            "protocolVersion": mod.protocol_version(),
            "servers": mod.server_view(),
            "tools": mod.list_tool_meta(),
            "toolNode": mod.tool_node_view(),
            "error": "",
        }
    except Exception as e:  # pragma: no cover - 防御性兜底
        fallback["error"] = f"{type(e).__name__}: {e}"
        return fallback


__all__ = [
    "build_graph",
    "get_graph",
    "graph_topology",
    "langgraph_version",
    "LANGGRAPH_AVAILABLE",
]
