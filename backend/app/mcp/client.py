"""MCP 客户端：统一的工具通道（列举 / 调用 / schema）。

- **内置服务器**走 in-process 传输：离线可用，Harness 能力探测层使用的正是这条通道；
- **外部服务器**（``stdio`` / ``sse``）需要官方 ``mcp`` SDK；未安装时该服务器标记为
  ``available=False``，其工具调用返回 ``{"_mcp_missing": True}``，
  由 ``harness.capabilities`` 回退到内置 toolbox，**不影响图执行**。
"""

from __future__ import annotations

import asyncio
import importlib
import json
from typing import Any, Dict, List, Optional, Tuple

from app.mcp.protocol import (
    MCP_PROTOCOL_VERSION,
    METHOD_TOOLS_CALL,
    MCPTool,
    content_of,
    request,
    unwrap,
)
from app.mcp.runtime import reset_context, use_context
from app.mcp.servers import SERVERS, MCPRegistry

_SDK_CACHE: Dict[str, Any] = {}


# ---------- 可选依赖：官方 mcp SDK ----------


def mcp_sdk_available() -> bool:
    """是否可用官方 ``mcp`` SDK（外部 stdio / sse 服务器依赖）。"""
    if "available" not in _SDK_CACHE:
        try:
            importlib.import_module("mcp")
            _SDK_CACHE["available"] = True
            _SDK_CACHE["error"] = ""
        except Exception as exc:
            _SDK_CACHE["available"] = False
            _SDK_CACHE["error"] = f"{type(exc).__name__}: {exc}"
    return bool(_SDK_CACHE["available"])


def sdk_error() -> str:
    """SDK 不可用的原因（可用时为空串）。"""
    mcp_sdk_available()
    return str(_SDK_CACHE.get("error") or "")


# ---------- 外部服务器调用（需 mcp SDK） ----------


async def _stdio_call(
    spec: Any, tool_name: str, arguments: Dict[str, Any]
) -> Dict[str, Any]:
    """经 stdio 调用外部 MCP 服务器（需官方 SDK）。"""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=spec.command or "",
        args=list(spec.args or ()),
        env=dict(spec.env) or None,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments or {})
            return _session_content(result)


def _session_content(result: Any) -> Dict[str, Any]:
    """把 SDK 返回的 CallToolResult 归一化为 dict。"""
    structured = getattr(result, "structuredContent", None)
    if isinstance(structured, dict) and structured:
        return structured
    for item in getattr(result, "content", None) or []:
        text = getattr(item, "text", None)
        if isinstance(text, str) and text.strip():
            try:
                parsed = json.loads(text)
            except Exception:
                return {"text": text}
            return parsed if isinstance(parsed, dict) else {"result": parsed}
    return {}


class MCPClient:
    """MCP 客户端：聚合注册表内服务器的工具，并统一调用。"""

    def __init__(self, registry: Optional[MCPRegistry] = None) -> None:
        self._registry = registry if registry is not None else SERVERS

    # ---------- 列举 ----------

    def list_tools(self) -> List[MCPTool]:
        return self._registry.tools()

    def tool_names(self) -> List[str]:
        return [tool.name for tool in self.list_tools()]

    def tool(self, name: str) -> Optional[MCPTool]:
        return self._registry.tool(name)

    def tool_meta(self, name: str) -> Optional[Dict[str, Any]]:
        tool = self.tool(name)
        return tool.to_dict() if tool is not None else None

    def tool_meta_list(self) -> List[Dict[str, Any]]:
        """工具元数据（供拓扑 / 只读接口展示）。"""
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.input_schema,
                "server": tool.server,
            }
            for tool in self.list_tools()
        ]

    def tool_definitions(self) -> List[Dict[str, Any]]:
        """OpenAI function-calling 形式的工具定义（供大模型绑定）。"""
        return [tool.to_function() for tool in self.list_tools()]

    def list_servers(self) -> List[Dict[str, Any]]:
        """服务器视图：内置 + 外部声明，含可用状态。"""
        view: List[Dict[str, Any]] = []
        for server in self._registry.servers():
            item = server.spec.to_dict()
            item["toolCount"] = len(server.list_tools())
            available, reason = self._server_status(server.spec.transport)
            item["available"] = available
            item["reason"] = reason
            view.append(item)
        for spec in self._registry.external_specs():
            available, reason = self._server_status(spec.transport)
            view.append(
                {
                    **spec.to_dict(),
                    "toolCount": 0,
                    "available": available,
                    "reason": reason,
                }
            )
        return view

    def _server_status(self, transport: str) -> Tuple[bool, str]:
        if transport == "in-process":
            return True, ""
        if not mcp_sdk_available():
            return False, f"未安装官方 mcp SDK（{sdk_error()}）"
        return True, ""

    def stats(self) -> Dict[str, Any]:
        servers = self.list_servers()
        return {
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "sdkAvailable": mcp_sdk_available(),
            "sdkError": sdk_error(),
            "serverCount": len(servers),
            "onlineServers": sum(1 for s in servers if s.get("available")),
            "toolCount": len(self.list_tools()),
            "toolNames": self.tool_names(),
        }

    # ---------- 调用 ----------

    def call_tool(
        self,
        name: str,
        payload: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """调用 MCP 工具。

        工具未注册 / 服务器不可用时返回 ``{"_mcp_missing": True, ...}``，
        调用方据此回退到内置实现。
        """
        server_name = self._registry.server_of(name)
        if not server_name:
            return {
                "_mcp_missing": True,
                "tool": name,
                "reason": "工具未注册到任何 MCP 服务器",
            }
        server = self._registry.get(server_name)
        if server is None:
            return {
                "_mcp_missing": True,
                "tool": name,
                "reason": f"服务器不可用: {server_name}",
            }

        arguments = dict(payload or {})

        if server.spec.transport != "in-process":
            remote = self._remote_call(server.spec, name, arguments)
            if remote is None:
                return {
                    "_mcp_missing": True,
                    "tool": name,
                    "server": server_name,
                    "reason": "外部 MCP 服务器不可用（需官方 mcp SDK）",
                }
            return remote

        token = use_context(context) if context is not None else None
        try:
            message = server.handle(
                request(METHOD_TOOLS_CALL, {"name": name, "arguments": arguments})
            )
        finally:
            reset_context(token)
        try:
            result = unwrap(message)
        except ValueError as exc:
            return {"error": str(exc), "tool": name, "server": server_name}
        content = content_of(result)
        if content.get("_mcp_missing"):
            return content
        return content

    def _remote_call(
        self, spec: Any, tool_name: str, arguments: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """调用外部 MCP 服务器；SDK 缺失或调用失败返回 None（上层降级）。"""
        if not mcp_sdk_available():
            return None
        if not spec.command and not spec.url:
            return None
        try:
            return asyncio.run(_stdio_call(spec, tool_name, arguments))
        except Exception:
            return None


# 全局客户端：Harness 能力探测层与服务层共用
MCP_CLIENT: MCPClient = MCPClient(SERVERS)


__all__ = [
    "MCPClient",
    "MCP_CLIENT",
    "mcp_sdk_available",
    "sdk_error",
]
