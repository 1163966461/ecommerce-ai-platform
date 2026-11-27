"""MCP → LangGraph 工具桥。

把 MCP 工具转成 LangChain ``StructuredTool``，再用 ``langgraph.prebuilt.ToolNode``
组成**工具节点**（并可编译成可挂载的子图），使同一批平台工具：

- 既能被 Harness 直接调用（经 ``capabilities.call_tool``）；
- 也能作为 **LangGraph 节点**参与 ReAct 式「模型决策 → 工具执行 → 回填」回路。

依赖（``langchain_core`` / ``langgraph``）缺失时 ``build_tool_node`` /
``build_tool_subgraph`` 返回 ``None``，并提供 :func:`run_tool_calls` 纯 Python
兜底执行器，保证任何环境下工具都能被编排调用。
"""

from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List, Optional

from app.mcp.client import MCP_CLIENT, MCPClient
from app.mcp.protocol import MCPTool
from app.mcp.runtime import current_context, reset_context, use_context

TOOL_NODE_NAME = "mcp_tools"

_BRIDGE_CACHE: Dict[str, Any] = {}

_PY_TYPES: Dict[str, Any] = {
    "string": str,
    "integer": int,
    "number": float,
    "boolean": bool,
    "object": dict,
    "array": list,
}


def langchain_ready() -> bool:
    """``langchain_core`` 与 ``langgraph.prebuilt.ToolNode`` 是否可用。"""
    if "ready" not in _BRIDGE_CACHE:
        try:
            from langchain_core.tools import StructuredTool  # noqa: F401
            from langgraph.prebuilt import ToolNode  # noqa: F401

            _BRIDGE_CACHE["ready"] = True
            _BRIDGE_CACHE["error"] = ""
        except Exception as exc:
            _BRIDGE_CACHE["ready"] = False
            _BRIDGE_CACHE["error"] = f"{type(exc).__name__}: {exc}"
    return bool(_BRIDGE_CACHE["ready"])


def bridge_error() -> str:
    langchain_ready()
    return str(_BRIDGE_CACHE.get("error") or "")


def _args_model(name: str, schema: Dict[str, Any]) -> Any:
    """按 JSON Schema 生成 pydantic 入参模型（供 StructuredTool 使用）。"""
    from typing import Any as _Any, Optional as _Optional

    from pydantic import create_model

    properties = (schema or {}).get("properties") or {}
    required = set((schema or {}).get("required") or [])
    fields: Dict[str, Any] = {}
    for key, meta in properties.items():
        py_type = _PY_TYPES.get((meta or {}).get("type"), _Any)
        fields[key] = (py_type, ...) if key in required else (_Optional[py_type], None)
    return create_model(f"{name}_Args", **fields)


def build_langchain_tools(
    client: Optional[MCPClient] = None,
    tools: Optional[Iterable[MCPTool]] = None,
) -> List[Any]:
    """把 MCP 工具转成 LangChain ``StructuredTool`` 列表（依赖缺失返回空列表）。"""
    if not langchain_ready():
        return []
    from langchain_core.tools import StructuredTool

    client = client or MCP_CLIENT
    items = list(tools) if tools is not None else client.list_tools()

    built: List[Any] = []
    for tool in items:

        def _invoke(_name: str = tool.name, **kwargs: Any) -> str:
            result = client.call_tool(_name, kwargs, current_context())
            return json.dumps(result, ensure_ascii=False, default=str)

        built.append(
            StructuredTool.from_function(
                func=_invoke,
                name=tool.name,
                description=tool.description or f"MCP 工具 {tool.name}",
                args_schema=_args_model(tool.name, tool.input_schema),
            )
        )
    return built


def build_tool_node(
    tools: Optional[Iterable[Any]] = None, *, client: Optional[MCPClient] = None
) -> Optional[Any]:
    """构建 LangGraph 工具节点（``ToolNode``）；依赖缺失返回 ``None``。"""
    if not langchain_ready():
        return None
    from langgraph.prebuilt import ToolNode

    resolved = (
        list(tools) if tools is not None else build_langchain_tools(client=client)
    )
    if not resolved:
        return None
    return ToolNode(resolved)


def build_tool_subgraph(
    node_name: str = TOOL_NODE_NAME, *, client: Optional[MCPClient] = None
) -> Optional[Any]:
    """把工具节点编译成可挂载的 LangGraph 子图（``MessageState`` 流）。"""
    node = build_tool_node(client=client)
    if node is None:
        return None
    from langgraph.graph import END as LG_END
    from langgraph.graph import START as LG_START
    from langgraph.graph import MessagesState, StateGraph

    graph = StateGraph(MessagesState)
    graph.add_node(node_name, node)
    graph.add_edge(LG_START, node_name)
    graph.add_edge(node_name, LG_END)
    return graph.compile()


def tool_node_view() -> Dict[str, Any]:
    """工具节点视图（供拓扑 / 只读接口展示）。"""
    ready = langchain_ready()
    return {
        "name": TOOL_NODE_NAME,
        "available": ready,
        "toolCount": len(MCP_CLIENT.list_tools()) if ready else 0,
        "error": bridge_error(),
    }


def run_tool_calls(
    tool_calls: Iterable[Any],
    *,
    client: Optional[MCPClient] = None,
    context: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """执行一批工具调用（``ToolNode`` 的等价兜底执行器）。

    ``tool_calls`` 每项为 ``{"id": ..., "name": ..., "args"/"arguments": {...}}``
    或具备同名属性的对象。
    """
    client = client or MCP_CLIENT
    token = use_context(context) if context is not None else None
    results: List[Dict[str, Any]] = []
    try:
        for call in tool_calls or []:
            if isinstance(call, dict):
                name = call.get("name")
                args = call.get("args") or call.get("arguments") or {}
                call_id = call.get("id")
            else:
                name = getattr(call, "name", None)
                args = getattr(call, "args", None) or {}
                call_id = getattr(call, "id", None)
            if not name:
                continue
            content = client.call_tool(str(name), dict(args or {}), current_context())
            results.append(
                {
                    "id": call_id,
                    "name": str(name),
                    "ok": "error" not in content,
                    "content": content,
                }
            )
    finally:
        reset_context(token)
    return results


__all__ = [
    "TOOL_NODE_NAME",
    "langchain_ready",
    "bridge_error",
    "build_langchain_tools",
    "build_tool_node",
    "build_tool_subgraph",
    "run_tool_calls",
    "tool_node_view",
]
