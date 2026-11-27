"""MCP 协议层：JSON-RPC 2.0 消息与工具 / 服务器描述结构。

内置 in-process 传输只需要协议消息本身，因此这里不依赖官方 ``mcp`` SDK，
离线即可工作；方法名与返回结构对齐 MCP 规范（``initialize`` / ``tools/list`` /
``tools/call`` / ``ping``）。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

JSONRPC_VERSION = "2.0"
MCP_PROTOCOL_VERSION = "2024-11-05"

# JSON-RPC 标准错误码
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

# MCP 协议方法名
METHOD_INITIALIZE = "initialize"
METHOD_PING = "ping"
METHOD_TOOLS_LIST = "tools/list"
METHOD_TOOLS_CALL = "tools/call"


@dataclass(frozen=True)
class MCPTool:
    """一个可被 MCP 调用的工具（含入参 schema）。"""

    name: str
    description: str = ""
    input_schema: Dict[str, Any] = field(default_factory=dict)
    server: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
            "server": self.server,
        }

    def to_function(self) -> Dict[str, Any]:
        """OpenAI function-calling 形式（供大模型绑定工具）。"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.input_schema or {"type": "object", "properties": {}},
            },
        }


@dataclass(frozen=True)
class MCPServerSpec:
    """MCP 服务器描述（in-process / stdio / sse）。"""

    name: str
    title: str = ""
    version: str = "0.1.0"
    transport: str = "in-process"
    description: str = ""
    command: str = ""
    args: Tuple[str, ...] = ()
    url: str = ""
    env: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "title": self.title,
            "version": self.version,
            "transport": self.transport,
            "description": self.description,
            "command": self.command,
            "args": list(self.args),
            "url": self.url,
        }


def request(
    method: str, params: Optional[Dict[str, Any]] = None, *, msg_id: int = 1
) -> Dict[str, Any]:
    """构造 JSON-RPC 请求。"""
    return {
        "jsonrpc": JSONRPC_VERSION,
        "id": msg_id,
        "method": method,
        "params": params or {},
    }


def response(msg_id: Any, result: Any) -> Dict[str, Any]:
    """构造 JSON-RPC 成功响应。"""
    return {"jsonrpc": JSONRPC_VERSION, "id": msg_id, "result": result}


def error_response(
    msg_id: Any, code: int, message: str, data: Any = None
) -> Dict[str, Any]:
    """构造 JSON-RPC 错误响应。"""
    payload: Dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        payload["data"] = data
    return {"jsonrpc": JSONRPC_VERSION, "id": msg_id, "error": payload}


def unwrap(message: Dict[str, Any]) -> Any:
    """从 JSON-RPC 响应中取出 ``result``；含 ``error`` 时抛 ``ValueError``。"""
    if not isinstance(message, dict):
        raise ValueError("非法 MCP 响应：不是 JSON 对象")
    if "error" in message:
        err = message.get("error") or {}
        raise ValueError(f"MCP 错误 {err.get('code')}: {err.get('message')}")
    return message.get("result")


def content_of(result: Any) -> Dict[str, Any]:
    """把 ``tools/call`` 的结果归一化为 dict。

    兼容三种形态：``structuredContent`` 字段、``content`` 数组内的 JSON 项、
    直接就是 dict 的结果。
    """
    if not isinstance(result, dict):
        return {}
    structured = result.get("structuredContent")
    if isinstance(structured, dict) and structured:
        return structured
    content = result.get("content")
    if isinstance(content, list):
        for item in content:
            if isinstance(item, dict) and isinstance(item.get("json"), dict):
                return item["json"]
        return {}
    return result


__all__ = [
    "JSONRPC_VERSION",
    "MCP_PROTOCOL_VERSION",
    "PARSE_ERROR",
    "INVALID_REQUEST",
    "METHOD_NOT_FOUND",
    "INVALID_PARAMS",
    "INTERNAL_ERROR",
    "METHOD_INITIALIZE",
    "METHOD_PING",
    "METHOD_TOOLS_LIST",
    "METHOD_TOOLS_CALL",
    "MCPTool",
    "MCPServerSpec",
    "request",
    "response",
    "error_response",
    "unwrap",
    "content_of",
]
