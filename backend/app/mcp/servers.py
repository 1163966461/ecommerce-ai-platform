"""MCP 服务器：内置 in-process 服务器 + 服务器注册表。

平台把 ``app.harness.toolbox`` 的领域工具注册成标准 MCP 工具
（``tools/list`` + ``tools/call``），使同一批工具既能被 Harness 内部直接调用，
也能经 MCP 协议被外部客户端（含大模型工具调用）使用。

外部服务器（``stdio`` / ``sse``）通过环境变量 ``MCP_SERVERS`` 声明；
未安装官方 ``mcp`` SDK 或未配置时只影响这些外部服务器，内置服务器与图执行不受影响。
"""

from __future__ import annotations

import json
import os
from typing import Any, Callable, Dict, Iterable, List, Optional

from app.harness import toolbox
from app.mcp.protocol import (
    INTERNAL_ERROR,
    INVALID_PARAMS,
    INVALID_REQUEST,
    METHOD_INITIALIZE,
    METHOD_NOT_FOUND,
    METHOD_PING,
    METHOD_TOOLS_CALL,
    METHOD_TOOLS_LIST,
    MCP_PROTOCOL_VERSION,
    MCPServerSpec,
    MCPTool,
    error_response,
    response,
)
from app.mcp.runtime import current_context

ToolHandler = Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]]

PLATFORM_SERVER_NAME = "ecommerce-platform"
EXTERNAL_SERVERS_ENV = "MCP_SERVERS"


class MCPLocalServer:
    """进程内 MCP 服务器：注册工具并处理 JSON-RPC 请求。"""

    def __init__(self, spec: MCPServerSpec) -> None:
        self.spec = spec
        self._tools: Dict[str, MCPTool] = {}
        self._handlers: Dict[str, ToolHandler] = {}

    # ---------- 工具注册 ----------

    @property
    def name(self) -> str:
        return self.spec.name

    def register_tool(self, tool: MCPTool, handler: ToolHandler) -> MCPTool:
        self._tools[tool.name] = tool
        self._handlers[tool.name] = handler
        return tool

    def has_tool(self, name: str) -> bool:
        return name in self._tools

    def tool(self, name: str) -> Optional[MCPTool]:
        return self._tools.get(name)

    def list_tools(self) -> List[MCPTool]:
        return [self._tools[n] for n in sorted(self._tools)]

    # ---------- 工具调用 ----------

    def call(
        self,
        name: str,
        payload: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """执行工具；未注册时返回 ``_mcp_missing`` 标记（由上层回退内置实现）。"""
        handler = self._handlers.get(name)
        if handler is None:
            return {"_mcp_missing": True, "tool": name, "server": self.name}
        resolved = dict(context) if context is not None else current_context()
        return handler(dict(payload or {}), resolved)

    # ---------- 协议处理 ----------

    def handle(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """处理一条 JSON-RPC 请求，返回 JSON-RPC 响应。"""
        if not isinstance(message, dict):
            return error_response(None, INVALID_REQUEST, "请求必须是 JSON 对象")

        msg_id = message.get("id")
        method = message.get("method")
        params = message.get("params")
        params = params if isinstance(params, dict) else {}

        if method == METHOD_INITIALIZE:
            return response(
                msg_id,
                {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "serverInfo": self.spec.to_dict(),
                    "capabilities": {"tools": {"listChanged": False}},
                },
            )
        if method == METHOD_PING:
            return response(msg_id, {})
        if method == METHOD_TOOLS_LIST:
            return response(msg_id, {"tools": [t.to_dict() for t in self.list_tools()]})
        if method == METHOD_TOOLS_CALL:
            tool_name = params.get("name")
            if not isinstance(tool_name, str) or not tool_name:
                return error_response(msg_id, INVALID_PARAMS, "缺少工具名 name")
            if not self.has_tool(tool_name):
                return error_response(
                    msg_id, METHOD_NOT_FOUND, f"未注册的工具: {tool_name}"
                )
            arguments = params.get("arguments")
            arguments = arguments if isinstance(arguments, dict) else {}
            try:
                content = self.call(tool_name, arguments, current_context())
            except Exception as exc:  # pragma: no cover - 防御性兜底
                return error_response(
                    msg_id, INTERNAL_ERROR, f"{type(exc).__name__}: {exc}"
                )
            return response(
                msg_id,
                {
                    "content": [{"type": "json", "json": content}],
                    "structuredContent": content,
                    "isError": False,
                },
            )
        return error_response(msg_id, METHOD_NOT_FOUND, f"未知方法: {method}")


# ---------- 内置平台服务器 ----------


def _toolbox_handler(tool_name: str) -> ToolHandler:
    """把 toolbox 工具包装成 MCP 工具处理器（保留 context 参数）。"""

    def _handler(payload: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        return toolbox.execute_tool(tool_name, payload, context)

    return _handler


def build_platform_server() -> MCPLocalServer:
    """内置 in-process 服务器：暴露全部平台领域工具。"""
    server = MCPLocalServer(
        MCPServerSpec(
            name=PLATFORM_SERVER_NAME,
            title="快手电商平台工具服务",
            version="1.0.0",
            transport="in-process",
            description=(
                "以 MCP 协议暴露平台领域工具：商品池 / 类目基准 / 受众建模 / "
                "创意生成 / 商品排序 / ROI 估算 / 出价策略"
            ),
        )
    )
    for tool_name in toolbox.tool_names():
        meta = toolbox.TOOL_SPECS.get(tool_name) or {}
        server.register_tool(
            MCPTool(
                name=tool_name,
                description=str(meta.get("description") or ""),
                input_schema=meta.get("parameters")
                or {"type": "object", "properties": {}},
                server=PLATFORM_SERVER_NAME,
            ),
            _toolbox_handler(tool_name),
        )
    return server


# ---------- 外部服务器声明 ----------


def external_specs(raw: Optional[str] = None) -> List[MCPServerSpec]:
    """解析 ``MCP_SERVERS`` 声明的外部服务器。

    取值形如 ``[{"name":"fs","transport":"stdio","command":"npx","args":["-y","..."]}]``。
    """
    value = raw if raw is not None else os.environ.get(EXTERNAL_SERVERS_ENV, "")
    value = (value or "").strip()
    if not value:
        return []
    try:
        data: Any = json.loads(value)
    except Exception:
        return []
    if isinstance(data, dict):
        data = data.get("servers") or []
    if not isinstance(data, list):
        return []

    specs: List[MCPServerSpec] = []
    for item in data:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        args = item.get("args")
        args = tuple(str(a) for a in args) if isinstance(args, list) else ()
        env = item.get("env")
        env = {str(k): str(v) for k, v in env.items()} if isinstance(env, dict) else {}
        specs.append(
            MCPServerSpec(
                name=str(item["name"]),
                title=str(item.get("title") or item["name"]),
                version=str(item.get("version") or "0.1.0"),
                transport=str(item.get("transport") or "stdio"),
                description=str(item.get("description") or ""),
                command=str(item.get("command") or ""),
                args=args,
                url=str(item.get("url") or ""),
                env=env,
            )
        )
    return specs


# ---------- 服务器注册表 ----------


class MCPRegistry:
    """服务器注册表：按名字登记内置服务器，并聚合其工具。"""

    def __init__(self, servers: Iterable[MCPLocalServer] = ()) -> None:
        self._servers: Dict[str, MCPLocalServer] = {}
        for server in servers:
            self.register(server)

    def register(
        self, server: MCPLocalServer, *, replace: bool = False
    ) -> MCPLocalServer:
        if server.name in self._servers and not replace:
            return self._servers[server.name]
        self._servers[server.name] = server
        return server

    def get(self, name: str) -> Optional[MCPLocalServer]:
        return self._servers.get(name)

    def names(self) -> List[str]:
        return sorted(self._servers)

    def servers(self) -> List[MCPLocalServer]:
        return [self._servers[n] for n in self.names()]

    def tools(self) -> List[MCPTool]:
        return [tool for server in self.servers() for tool in server.list_tools()]

    def tool(self, name: str) -> Optional[MCPTool]:
        for server in self.servers():
            found = server.tool(name)
            if found is not None:
                return found
        return None

    def server_of(self, tool_name: str) -> Optional[str]:
        for server in self.servers():
            if server.has_tool(tool_name):
                return server.name
        return None

    def external_specs(self) -> List[MCPServerSpec]:
        return external_specs()

    def stats(self) -> Dict[str, Any]:
        return {
            "serverCount": len(self._servers),
            "servers": self.names(),
            "toolCount": len(self.tools()),
            "toolNames": [t.name for t in self.tools()],
        }


# 全局注册表：导入即登记内置平台服务器（纯本地、无副作用）
SERVERS: MCPRegistry = MCPRegistry((build_platform_server(),))


__all__ = [
    "ToolHandler",
    "MCPLocalServer",
    "MCPRegistry",
    "SERVERS",
    "PLATFORM_SERVER_NAME",
    "EXTERNAL_SERVERS_ENV",
    "build_platform_server",
    "external_specs",
]
