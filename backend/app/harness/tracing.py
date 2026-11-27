"""Harness 运行追踪（Tracing）。

轻量自研追踪器，记录一次编排运行的时间线 span、耗时与计数，
不引入外部观测依赖（生产可替换为 OpenTelemetry / LangSmith）。

用途：
- runner 在每个节点执行前后开合 span，得到「哪个 Agent 花了多久」；
- 结果随 run 结果返回给前端，做编排可视化与性能排查。
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from contextvars import ContextVar, Token
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Optional


def _now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


class TraceRecorder:
    """一次编排运行的追踪记录器。"""

    def __init__(self, run_id: str, engine: str = "langgraph") -> None:
        self.run_id = run_id
        self.engine = engine
        self.started_at = _now_iso()
        self._t0 = time.perf_counter()
        self.spans: List[Dict[str, Any]] = []
        self.counters: Dict[str, int] = {
            "nodes": 0,
            "errors": 0,
            "llmCalls": 0,
            "toolCalls": 0,
        }

    # ---------- span ----------

    @contextmanager
    def span(
        self, name: str, kind: str = "node", **attributes: Any
    ) -> Iterator[Dict[str, Any]]:
        """开一个 span：进入记开始，退出记耗时与状态。"""
        span: Dict[str, Any] = {
            "name": name,
            "kind": kind,
            "startedAt": _now_iso(),
            "attributes": {k: v for k, v in attributes.items() if v is not None},
        }
        t0 = time.perf_counter()
        try:
            yield span
            span["status"] = "ok"
        except Exception as e:  # 异常也要留痕，再把异常抛回给调用方
            span["status"] = "error"
            span["error"] = f"{type(e).__name__}: {e}"
            self.counters["errors"] += 1
            raise
        finally:
            span["latencyMs"] = int((time.perf_counter() - t0) * 1000)
            self.spans.append(span)

    # ---------- 计数 ----------

    def count(self, key: str, delta: int = 1) -> None:
        self.counters[key] = self.counters.get(key, 0) + delta

    # ---------- 输出 ----------

    def to_dict(self) -> Dict[str, Any]:
        latency = int((time.perf_counter() - self._t0) * 1000)
        node_spans = [s for s in self.spans if s.get("kind") == "node"]
        return {
            "runId": self.run_id,
            "engine": self.engine,
            "startedAt": self.started_at,
            "finishedAt": _now_iso(),
            "latencyMs": latency,
            "counters": dict(self.counters),
            "nodeLatencyMs": {s["name"]: s["latencyMs"] for s in node_spans},
            "spans": self.spans,
        }

    def node_events(self) -> List[Dict[str, Any]]:
        """从 span 派生的精简时间线（前端甘特图用）。"""
        return [
            {
                "node": s["name"],
                "kind": s.get("kind", "node"),
                "status": s.get("status", "ok"),
                "latencyMs": s.get("latencyMs", 0),
                "agent": (s.get("attributes") or {}).get("agent"),
            }
            for s in self.spans
        ]


def new_trace(run_id: str, engine: str = "langgraph") -> TraceRecorder:
    return TraceRecorder(run_id, engine)


# ---------- 当前运行的追踪器（ContextVar 注入） ----------
#
# 图节点是「进程内缓存的纯函数」，无法携带运行时对象，
# 因此用 ContextVar 注入当前运行的 tracer：节点内部自行开合 span，
# 两种执行引擎（langgraph / builtin）都能得到一致的追踪粒度。

_CURRENT_TRACER: ContextVar[Optional[TraceRecorder]] = ContextVar(
    "harness_current_tracer", default=None
)


def use_tracer(tracer: TraceRecorder) -> Token:
    """把 tracer 设为当前运行的追踪器，返回 token 供恢复。"""
    return _CURRENT_TRACER.set(tracer)


def reset_tracer(token: Token) -> None:
    """恢复 tracer 上下文。"""
    try:
        _CURRENT_TRACER.reset(token)
    except Exception:  # pragma: no cover - 上下文已被销毁时忽略
        pass


def current_tracer() -> Optional[TraceRecorder]:
    return _CURRENT_TRACER.get()


@contextmanager
def node_span(name: str, **attributes: Any) -> Iterator[Optional[Dict[str, Any]]]:
    """节点级 span：没有活动 tracer 时退化为空上下文（零开销）。"""
    tracer = current_tracer()
    if tracer is None:
        yield None
        return
    with tracer.span(name, kind="node", **attributes) as span:
        yield span
