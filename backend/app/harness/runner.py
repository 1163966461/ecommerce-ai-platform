"""Harness 执行入口（runner）。

两种执行引擎，对外接口一致：
1. `langgraph`：调用编译后的 StateGraph（默认，支持 checkpoint / 可视化等生态能力）；
2. `builtin`：内置顺序执行器，语义与图一致（supervisor 决策 + 节点执行 + 状态合并），
   用于 langgraph 不可用或图执行异常时的降级，保证「任何环境下都能端到端跑通」。

对外只暴露结构化结果（camelCase，直接可给前端）：
    run_orchestration(request, context) -> dict
    iter_orchestration(...) -> 生成器（逐节点产出，供 SSE / 编排动画使用）
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Dict, Generator, List, Optional

from app.harness import capabilities, tracing
from app.harness.graph import LANGGRAPH_AVAILABLE, LANGGRAPH_ERROR, get_graph
from app.harness.nodes import AGENT_NODE_FUNCS, route_supervisor, supervisor_node
from app.harness.registry import AGENT_SPECS, DEFAULT_MAX_STEPS, END, plan_for
from app.harness.tracing import TraceRecorder

# 与 langgraph 状态 reducer 保持一致：这几个 key 是「追加」语义
_ADDITIVE_KEYS = ("events", "errors", "completed")


def _new_run_id() -> str:
    return f"run-{uuid.uuid4().hex[:12]}"


def build_initial_state(
    request: Optional[Dict[str, Any]] = None,
    context: Optional[Dict[str, Any]] = None,
    *,
    mode: Optional[str] = None,
    agents: Optional[List[str]] = None,
    skip: Optional[List[str]] = None,
    max_steps: Optional[int] = None,
    run_id: Optional[str] = None,
) -> Dict[str, Any]:
    """把外部请求整理成图的初始状态。"""
    req: Dict[str, Any] = dict(request or {})
    if mode:
        req["mode"] = mode
    if agents:
        req["agents"] = list(agents)
    if skip:
        req["skip"] = list(skip)

    effective_mode = (req.get("mode") or "full").lower()
    plan = plan_for(effective_mode, req.get("agents"), req.get("skip"))
    full_order = [s.key for s in AGENT_SPECS]
    skipped = [k for k in full_order if k not in plan]

    return {
        "run_id": run_id or _new_run_id(),
        "goal": req.get("goal") or "conversion",
        "mode": effective_mode,
        "request": req,
        "context": dict(context or {}),
        "order": plan,
        "pending": plan,
        "completed": [],
        "skipped": skipped,
        "outputs": {},
        "events": [],
        "errors": [],
        "steps": 0,
        "max_steps": int(max_steps or DEFAULT_MAX_STEPS),
        "passes": 0,
        "finished": False,
        "llm_used": False,
    }


def _apply_update(
    state: Dict[str, Any], update: Optional[Dict[str, Any]]
) -> Dict[str, Any]:
    """按 reducer 语义把节点增量合并进状态（内置执行器使用）。"""
    for key, value in (update or {}).items():
        if key in _ADDITIVE_KEYS and isinstance(value, list):
            state[key] = list(state.get(key) or []) + value
        elif key == "outputs" and isinstance(value, dict):
            state["outputs"] = {**(state.get("outputs") or {}), **value}
        else:
            state[key] = value
    return state


def _run_builtin(state: Dict[str, Any]) -> Dict[str, Any]:
    """内置执行器：语义与 LangGraph 图一致（supervisor 决策 -> 节点执行 -> 回环）。"""
    max_steps = int(state.get("max_steps") or DEFAULT_MAX_STEPS)
    guard = 0
    while True:
        guard += 1
        if guard > max_steps * 2 + 4:  # 二级护栏：防止实现缺陷导致死循环
            state["errors"] = list(state.get("errors") or []) + [
                "内置执行器触发二级护栏，强制结束"
            ]
            state["finished"] = True
            break
        _apply_update(state, supervisor_node(state))
        nxt = route_supervisor(state)
        if nxt == END:
            break
        key = state.get("next_agent")
        node_fn = AGENT_NODE_FUNCS.get(key)
        if not node_fn:
            state["errors"] = list(state.get("errors") or []) + [f"未知节点: {key}"]
            break
        _apply_update(state, node_fn(state))
    return state


def _execute(
    state: Dict[str, Any], tracer: TraceRecorder, prefer_langgraph: bool = True
) -> Dict[str, Any]:
    """执行编排：优先 LangGraph，失败则降级内置执行器。"""
    if prefer_langgraph and LANGGRAPH_AVAILABLE:
        tracer.engine = "langgraph"
        try:
            graph = get_graph()
            config = {
                "recursion_limit": int(state.get("max_steps") or DEFAULT_MAX_STEPS) * 2
                + 8
            }
            result = graph.invoke(state, config=config)
            return result if isinstance(result, dict) else state
        except Exception as e:  # 图执行异常 -> 降级内置执行器（记录原因，不吞错）
            tracer.engine = "builtin"
            env = dict(state)
            env["errors"] = list(env.get("errors") or []) + [
                f"langgraph 执行失败，降级内置执行器: {type(e).__name__}: {e}"
            ]
            env["completed"] = []
            env["outputs"] = {}
            env["events"] = list(env.get("events") or [])
            env["steps"] = 0
            env["pending"] = list(env.get("order") or [])
            env["passes"] = 0
            env["finished"] = False
            return _run_builtin(env)

    tracer.engine = "builtin"
    if not LANGGRAPH_AVAILABLE:
        state["errors"] = list(state.get("errors") or []) + [
            f"langgraph 不可用，使用内置执行器: {LANGGRAPH_ERROR}"
        ]
    return _run_builtin(state)


def _agents_in_order(state: Dict[str, Any]) -> List[Dict[str, Any]]:
    """按实际执行顺序（去重）返回各 Agent 产出。"""
    outputs = state.get("outputs") or {}
    ordered: List[Dict[str, Any]] = []
    seen = set()
    for key in list(state.get("completed") or []) + [s.key for s in AGENT_SPECS]:
        if key in seen or key not in outputs:
            continue
        seen.add(key)
        ordered.append(outputs[key])
    return ordered


def _compose_summary(state: Dict[str, Any]) -> str:
    agents = _agents_in_order(state)
    if not agents:
        return "本次编排未执行任何 Agent"
    head = "；".join(f"{a.get('title')}：{a.get('summary')}" for a in agents[:2])
    tail = f"（共 {len(agents)} 个 Agent，{len(state.get('events') or [])} 条编排事件）"
    return head + tail


def orchestration_result(
    state: Dict[str, Any], tracer: TraceRecorder, status: str = "completed"
) -> Dict[str, Any]:
    """把最终状态整理成对外结构化结果（camelCase）。"""
    outputs = state.get("outputs") or {}
    errors = list(state.get("errors") or [])
    return {
        "runId": state.get("run_id"),
        "status": "failed" if errors and not outputs else status,
        "engine": tracer.engine,
        "pattern": "supervisor",
        "mode": state.get("mode"),
        "goal": state.get("goal"),
        "order": list(state.get("order") or []),
        "completed": list(state.get("completed") or []),
        "skipped": list(state.get("skipped") or []),
        "steps": int(state.get("steps") or 0),
        "passes": int(state.get("passes") or 0),
        "finished": bool(state.get("finished")),
        "llmUsed": bool(state.get("llm_used")),
        "agents": _agents_in_order(state),
        "outputs": outputs,
        "timeline": list(state.get("events") or []),
        "errors": errors,
        "trace": tracer.to_dict(),
        "capabilities": capabilities.capability_report(),
        "summary": _compose_summary(state),
    }


def run_orchestration(
    request: Optional[Dict[str, Any]] = None,
    context: Optional[Dict[str, Any]] = None,
    *,
    mode: Optional[str] = None,
    agents: Optional[List[str]] = None,
    skip: Optional[List[str]] = None,
    max_steps: Optional[int] = None,
    run_id: Optional[str] = None,
) -> Dict[str, Any]:
    """执行一次完整编排，返回结构化结果（不抛业务异常，失败信息在 errors 中）。"""
    state = build_initial_state(
        request,
        context,
        mode=mode,
        agents=agents,
        skip=skip,
        max_steps=max_steps,
        run_id=run_id,
    )
    tracer = tracing.new_trace(
        state["run_id"], "langgraph" if LANGGRAPH_AVAILABLE else "builtin"
    )
    t0 = time.perf_counter()
    token = tracing.use_tracer(tracer)
    try:
        with tracer.span(
            "orchestration", kind="run", mode=state.get("mode"), goal=state.get("goal")
        ):
            final = _execute(state, tracer)
        tracer.count("nodes", len(final.get("completed") or []))
        tracer.count(
            "toolCalls", sum(len(o.get("tools") or []) for o in _agents_in_order(final))
        )
        if final.get("llm_used"):
            tracer.count("llmCalls", 1)
        tracer.count("errors", len(final.get("errors") or []))
        result = orchestration_result(final, tracer, status="completed")
        result["latencyMs"] = int((time.perf_counter() - t0) * 1000)
        return result
    except Exception as e:  # 极端兜底：编排层不允许把异常抛给 API
        return {
            "runId": state.get("run_id"),
            "status": "failed",
            "engine": tracer.engine,
            "mode": state.get("mode"),
            "order": list(state.get("order") or []),
            "completed": list(state.get("completed") or []),
            "agents": [],
            "outputs": {},
            "timeline": list(state.get("events") or []),
            "errors": [f"{type(e).__name__}: {e}"],
            "trace": tracer.to_dict(),
            "capabilities": capabilities.capability_report(),
            "summary": "编排执行失败",
            "latencyMs": int((time.perf_counter() - t0) * 1000),
        }
    finally:
        tracing.reset_tracer(token)


def iter_orchestration(
    request: Optional[Dict[str, Any]] = None,
    context: Optional[Dict[str, Any]] = None,
    **kwargs: Any,
) -> Generator[Dict[str, Any], None, None]:
    """逐节点产出编排过程（供 SSE / 编排动画）。LangGraph 不可用时退化为一次性执行。"""
    state = build_initial_state(
        request,
        context,
        mode=kwargs.get("mode"),
        agents=kwargs.get("agents"),
        skip=kwargs.get("skip"),
    )
    tracer = tracing.new_trace(
        state["run_id"], "langgraph" if LANGGRAPH_AVAILABLE else "builtin"
    )
    token = tracing.use_tracer(tracer)
    try:
        if not LANGGRAPH_AVAILABLE:
            final = _execute(state, tracer, prefer_langgraph=False)
            yield {"type": "final", "data": orchestration_result(final, tracer)}
            return
        graph = get_graph()
        config = {
            "recursion_limit": int(state.get("max_steps") or DEFAULT_MAX_STEPS) * 2 + 8
        }
        acc: Dict[str, Any] = dict(state)
        for chunk in graph.stream(state, config=config, stream_mode="updates"):
            for node_name_key, update in (chunk or {}).items():
                _apply_update(acc, update)
                yield {"type": "node", "node": node_name_key, "update": update}
        yield {"type": "final", "data": orchestration_result(acc, tracer)}
    finally:
        tracing.reset_tracer(token)


__all__ = [
    "run_orchestration",
    "iter_orchestration",
    "build_initial_state",
    "orchestration_result",
]
