"""MCP 运行时上下文（ContextVar 传递平台数据）。

LangGraph 的工具节点（``ToolNode``）在调用工具时只携带 ``arguments``，
无法携带平台上下文（当前商品 / 候选商品池）。因此用一个 ContextVar 承载：

.. code-block:: python

    use_context({"catalog": [...]})     # 图执行前注入
    current_context()                  # 工具处理器按需读取

显式传入的 ``context`` 优先，未传时回退到本 ContextVar。
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar, Token
from typing import Any, Dict, Iterator, Optional

_CURRENT_CONTEXT: ContextVar[Optional[Dict[str, Any]]] = ContextVar(
    "mcp_runtime_context", default=None
)


def use_context(context: Optional[Dict[str, Any]] = None) -> Token:
    """注入平台上下文，返回 token 供 ``reset_context`` 复位。"""
    return _CURRENT_CONTEXT.set(dict(context or {}))


def reset_context(token: Optional[Token]) -> None:
    """复位上下文（token 失效时静默忽略）。"""
    if token is None:
        return
    try:
        _CURRENT_CONTEXT.reset(token)
    except Exception:  # 防御性：token 已失效 / 跨上下文复位
        pass


def current_context() -> Dict[str, Any]:
    """当前平台上下文；未注入时返回空字典。"""
    value = _CURRENT_CONTEXT.get()
    return dict(value) if isinstance(value, dict) else {}


@contextmanager
def context_scope(context: Optional[Dict[str, Any]] = None) -> Iterator[Dict[str, Any]]:
    """``with`` 语法注入上下文，退出时自动复位。"""
    token = use_context(context)
    try:
        yield current_context()
    finally:
        reset_context(token)


__all__ = ["use_context", "reset_context", "current_context", "context_scope"]
