"""MCP 模块（Model Context Protocol）。

把平台工具以 **MCP 协议**统一暴露与调用，形成与 Harness 解耦的「工具通道」：

============  ==========================================================
模块           职责
============  ==========================================================
protocol.py   JSON-RPC 2.0 消息 + 工具 / 服务器描述结构
runtime.py    跨节点传递平台上下文的 ContextVar
servers.py    内置 in-process MCP 服务器（暴露 harness.toolbox 的领域工具）+ 注册表
client.py     MCP 客户端：统一 list / call，外部 stdio / sse 服务器可选
bridge.py     把 MCP 工具桥接为 LangGraph 可调用的工具节点（ToolNode / 子图）
============  ==========================================================

约定：Harness 能力探测层通过本模块暴露的 ``call_tool`` 取用，**签名与行为需保持稳定**
（``call_tool(name, payload, context)``，未注册的工具返回 ``{"_mcp_missing": True}``）。

未安装官方 ``mcp`` SDK 时，只有外部服务器不可用，内置服务器与图执行不受影响。

.. code-block:: python

    from app.mcp import call_tool, list_tool_meta, build_tool_node

    list_tool_meta()                                  # 内置服务器暴露的工具
    call_tool("category_benchmark", {"category": "数码配件"})
    build_tool_node()                                 # LangGraph 工具节点
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.mcp import runtime
from app.mcp.client import MCPClient, MCP_CLIENT, mcp_sdk_available, sdk_error
from app.mcp.protocol import (
    MCP_PROTOCOL_VERSION,
    MCPServerSpec,
    MCPTool,
)
from app.mcp.servers import (
    EXTERNAL_SERVERS_ENV,
    PLATFORM_SERVER_NAME,
    SERVERS,
    MCPLocalServer,
    MCPRegistry,
    build_platform_server,
    external_specs,
)
from app.mcp.bridge import (
    TOOL_NODE_NAME,
    build_langchain_tools,
    build_tool_node,
    build_tool_subgraph,
    bridge_error,
    langchain_ready,
    run_tool_calls,
    tool_node_view,
)


# ---------- 执行（Harness 能力探测约定入口） ----------


def call_tool(
    name: str,
    payload: Optional[Dict[str, Any]] = None,
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """调用 MCP 工具，返回 dict；工具未注册时返回 ``{"_mcp_missing": True}``。

    这是 Harness 能力探测层约定的入口名，**签名与行为需保持稳定**。
    """
    return MCP_CLIENT.call_tool(name, payload, context)


# ---------- 列举 ----------


def list_tools() -> List[Dict[str, Any]]:
    """全部 MCP 工具（含入参 schema 与所属服务器）。"""
    return [tool.to_dict() for tool in MCP_CLIENT.list_tools()]


def list_tool_meta() -> List[Dict[str, Any]]:
    """工具元数据（与拓扑 ``tools`` 字段同结构）。"""
    return MCP_CLIENT.tool_meta_list()


def tool_meta(name: str) -> Optional[Dict[str, Any]]:
    return MCP_CLIENT.tool_meta(name)


def tool_definitions() -> List[Dict[str, Any]]:
    """OpenAI function-calling 形式的工具定义（供大模型绑定）。"""
    return MCP_CLIENT.tool_definitions()


def list_servers() -> List[Dict[str, Any]]:
    """服务器视图：内置 + 外部声明，含可用状态与工具数。"""
    return MCP_CLIENT.list_servers()


# 与 list_servers 同义，供拓扑 / 只读接口使用
server_view = list_servers


def protocol_version() -> str:
    return MCP_PROTOCOL_VERSION


def mcp_available() -> bool:
    """内置 in-process 服务器是否可用（始终为 True）。"""
    return True


def stats() -> Dict[str, Any]:
    return MCP_CLIENT.stats()


def registry_stats() -> Dict[str, Any]:
    return SERVERS.stats()


__all__ = [
    "runtime",
    # 执行（约定入口）
    "call_tool",
    # 列举
    "list_tools",
    "list_tool_meta",
    "tool_meta",
    "tool_definitions",
    "list_servers",
    "server_view",
    "protocol_version",
    "mcp_available",
    "stats",
    "registry_stats",
    # 结构与注册表
    "MCPClient",
    "MCP_CLIENT",
    "MCPRegistry",
    "MCPLocalServer",
    "MCPTool",
    "MCPServerSpec",
    "SERVERS",
    "PLATFORM_SERVER_NAME",
    "EXTERNAL_SERVERS_ENV",
    "build_platform_server",
    "external_specs",
    "mcp_sdk_available",
    "sdk_error",
    # LangGraph 工具桥
    "TOOL_NODE_NAME",
    "build_langchain_tools",
    "build_tool_node",
    "build_tool_subgraph",
    "run_tool_calls",
    "tool_node_view",
    "langchain_ready",
    "bridge_error",
]
