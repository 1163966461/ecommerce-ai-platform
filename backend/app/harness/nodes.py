"""LangGraph 节点实现：1 个 supervisor（调度器）+ 4 个 Agent 节点。

编排形态（supervisor 模式，支持环路）：
    START -> supervisor --条件路由--> interest_agent / creative_agent / selection_agent / bidding_agent
             ^                                        |
             |________________________________________|    （每个 Agent 执行完回到 supervisor）
             supervisor --END--> 结束

supervisor 职责：
- 依据 mode / 显式指定 / 跳过项生成执行计划（拓扑顺序：兴趣推理 -> 创意 -> 选品 -> 出价）；
- 逐个派发待执行节点，维护 pending 队列与 steps 护栏；
- 支持「优化回路」：出价结果 ROI 低于目标且允许优化时，第二轮只重跑「创意 + 出价」。

Agent 节点职责：
- 组装输入（请求参数 + 上游 Agent 产出 + 上下文商品池）；
- 优先调用技能模块（app/skills）执行；技能不可用时走内置 toolbox 确定性实现；
- 通过能力层的软依赖使用提示词模块（app/prompts）与 MCP 工具通道（app/mcp）；
- 写出结构化产出、事件与错误，不抛异常（保障图级容错）。
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from app.harness import capabilities
from app.harness.registry import (
    AGENT_BY_KEY,
    AGENT_SPECS,
    DEFAULT_MAX_STEPS,
    END,
    REOPTIMIZE_PLAN,
    SUPERVISOR_NODE,
    plan_for,
)
from app.harness.state import OrchestrationState
from app.harness.tracing import node_span

DEFAULT_BUDGET = 1000.0


def _ts() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def _event(kind: str, **fields: Any) -> Dict[str, Any]:
    return {
        "type": kind,
        "ts": _ts(),
        **{k: v for k, v in fields.items() if v is not None},
    }


# ======================================================================
# supervisor 节点
# ======================================================================


def _needs_second_pass(state: OrchestrationState) -> Tuple[bool, float]:
    """是否需要第二轮优化：请求开启 optimize 且首轮 ROI 低于目标。"""
    request = state.get("request") or {}
    if not request.get("optimize"):
        return (False, 0.0)
    if int(state.get("passes") or 0) >= 1:
        return (False, 0.0)
    target = float(request.get("targetRoi") or 3.0)
    outputs = state.get("outputs") or {}
    bid_data = (outputs.get("bidding") or {}).get("data") or {}
    roi = float((bid_data.get("expected") or {}).get("roi") or 0.0)
    return (roi > 0 and roi < target, roi)


def _supervisor_impl(state: OrchestrationState) -> Dict[str, Any]:
    """调度器：决定下一步走向哪个 Agent，或结束本次编排。"""
    steps = int(state.get("steps") or 0) + 1
    max_steps = int(state.get("max_steps") or DEFAULT_MAX_STEPS)
    request = state.get("request") or {}

    if steps > max_steps:
        return {
            "next_agent": END,
            "finished": True,
            "steps": steps,
            "events": [
                _event(
                    "run.guard",
                    message=f"达到步数上限 {max_steps}，强制结束",
                    step=steps,
                )
            ],
        }

    first_call = int(state.get("steps") or 0) == 0
    pending = state.get("pending")
    if pending is None:
        # 兜底：调用方未预置执行计划时，现场按 mode / agents / skip 生成
        pending = plan_for(
            request.get("mode") or state.get("mode") or "full",
            request.get("agents"),
            request.get("skip"),
        )
    plan_event = (
        _event(
            "plan",
            order=list(state.get("order") or pending),
            mode=request.get("mode") or state.get("mode"),
            step=steps,
        )
        if first_call
        else None
    )

    if not pending:
        need, roi = _needs_second_pass(state)
        if need:
            passes = int(state.get("passes") or 0) + 1
            return {
                "next_agent": REOPTIMIZE_PLAN[0],
                "pending": list(REOPTIMIZE_PLAN[1:]),
                "passes": passes,
                "steps": steps,
                "events": [
                    _event(
                        "reoptimize",
                        message=f"首轮 ROI {roi} 低于目标，进入第 {passes + 1} 轮优化",
                        order=list(REOPTIMIZE_PLAN),
                        step=steps,
                    )
                ],
            }
        outputs = state.get("outputs") or {}
        return {
            "next_agent": END,
            "finished": True,
            "steps": steps,
            "events": [
                _event(
                    "run.end",
                    message="编排完成",
                    completed=list(state.get("completed") or []),
                    agents=list(outputs.keys()),
                    step=steps,
                )
            ],
        }

    nxt = pending[0]
    spec = AGENT_BY_KEY.get(nxt)
    events: List[Dict[str, Any]] = []
    if plan_event:
        events.append(plan_event)
    events.append(
        _event(
            "agent.dispatch",
            agent=nxt,
            node=spec.node if spec else None,
            title=spec.name if spec else nxt,
            step=steps,
        )
    )
    return {
        "next_agent": nxt,
        "pending": list(pending[1:]),
        "steps": steps,
        "events": events,
    }


def supervisor_node(state: OrchestrationState) -> Dict[str, Any]:
    """带追踪的 supervisor 节点（图节点入口）。"""
    with node_span(SUPERVISOR_NODE, role="orchestrator"):
        return _supervisor_impl(state)


def route_supervisor(state: OrchestrationState) -> str:
    """条件边路由函数：把 supervisor 的决策翻译成图节点名 / 结束标记。"""
    nxt = state.get("next_agent") or END
    if nxt == END:
        return END
    spec = AGENT_BY_KEY.get(nxt)
    return spec.node if spec else END


# ======================================================================
# Agent 节点：内置确定性实现（技能模块不可用时的兜底）
# ======================================================================


def _product_of(state: OrchestrationState) -> Dict[str, Any]:
    return ((state.get("context") or {}).get("product") or {}).copy()


def _budget_of(state: OrchestrationState) -> float:
    return float((state.get("request") or {}).get("budget") or DEFAULT_BUDGET)


def _local_interest(state: OrchestrationState) -> Tuple[Dict[str, Any], str, List[str]]:
    product = _product_of(state)
    context = state.get("context") or {}
    audience = capabilities.call_tool("build_audience", {"product": product}, context)
    bench = capabilities.call_tool(
        "category_benchmark", {"category": product.get("category")}, context
    )
    data = capabilities.public_view(audience)
    data["benchmark"] = capabilities.public_view(bench)
    return data, data.get("summary") or "", ["build_audience", "category_benchmark"]


def _local_creative(state: OrchestrationState) -> Tuple[Dict[str, Any], str, List[str]]:
    product = _product_of(state)
    context = state.get("context") or {}
    outputs = state.get("outputs") or {}
    audience = capabilities.public_view(
        (outputs.get("interest") or {}).get("data") or {}
    )
    bench = capabilities.public_view(
        capabilities.call_tool(
            "category_benchmark", {"category": product.get("category")}, context
        )
    )
    payload_audience = dict(audience)
    payload_audience["baseCtr"] = bench.get("ctr")
    result = capabilities.call_tool(
        "generate_creatives",
        {
            "product": product,
            "audience": payload_audience,
            "count": int((state.get("request") or {}).get("creativeCount") or 3),
        },
        context,
    )
    data = capabilities.public_view(result)
    data["benchmark"] = bench
    return data, data.get("summary") or "", ["generate_creatives", "category_benchmark"]


def _local_selection(
    state: OrchestrationState,
) -> Tuple[Dict[str, Any], str, List[str]]:
    product = _product_of(state)
    context = state.get("context") or {}
    request = state.get("request") or {}
    category = product.get("category")
    budget = _budget_of(state)

    pool = capabilities.public_view(
        capabilities.call_tool(
            "get_products", {"category": category, "limit": 6}, context
        )
    )
    ranked = capabilities.public_view(
        capabilities.call_tool(
            "rank_products",
            {
                "catalog": pool.get("items") or [],
                "goal": request.get("goal"),
                "limit": 3,
            },
            context,
        )
    )
    bench = capabilities.public_view(
        capabilities.call_tool("category_benchmark", {"category": category}, context)
    )
    top = (ranked.get("ranking") or [{}])[0]
    lift = 1.0 + max(0.0, float(top.get("score") or 0.6) - 0.6) * 0.5
    roi = capabilities.public_view(
        capabilities.call_tool(
            "estimate_roi",
            {
                "budget": budget,
                "cpm": bench.get("cpm"),
                "ctr": float(bench.get("ctr") or 0) * lift,
                "cvr": float(bench.get("cvr") or 0) * lift,
                "aov": bench.get("aov"),
            },
            context,
        )
    )

    data = {
        "pool": pool,
        "ranking": ranked.get("ranking") or [],
        "allRanking": ranked.get("allRanking") or [],
        "recommended": ranked.get("recommended") or [],
        "weights": ranked.get("weights") or {},
        "benchmark": bench,
        "roiEstimate": roi,
    }
    summary = (
        f"{ranked.get('summary') or ''}；预估 ROI {roi.get('roi')}，"
        f"转化 {roi.get('conversions')} 单"
    ).strip("；")
    return (
        data,
        summary,
        ["get_products", "rank_products", "category_benchmark", "estimate_roi"],
    )


def _local_bidding(state: OrchestrationState) -> Tuple[Dict[str, Any], str, List[str]]:
    product = _product_of(state)
    context = state.get("context") or {}
    outputs = state.get("outputs") or {}
    budget = _budget_of(state)
    selection = capabilities.public_view(
        (outputs.get("selection") or {}).get("data") or {}
    )
    audience = capabilities.public_view(
        (outputs.get("interest") or {}).get("data") or {}
    )
    bench = capabilities.public_view(
        capabilities.call_tool(
            "category_benchmark", {"category": product.get("category")}, context
        )
    )
    plan = capabilities.public_view(
        capabilities.call_tool(
            "plan_bidding",
            {
                "budget": budget,
                "benchmark": bench,
                "selection": selection,
                "audience": audience,
            },
            context,
        )
    )
    data = {
        "strategy": plan.get("strategy") or {},
        "benchmark": bench,
        "expected": (plan.get("strategy") or {}).get("expected") or {},
        "secondPass": int(state.get("passes") or 0) > 0,
    }
    return (
        data,
        plan.get("summary") or "",
        ["category_benchmark", "estimate_roi", "plan_bidding"],
    )


_LOCAL_IMPLS: Dict[
    str, Callable[[OrchestrationState], Tuple[Dict[str, Any], str, List[str]]]
] = {
    "interest": _local_interest,
    "creative": _local_creative,
    "selection": _local_selection,
    "bidding": _local_bidding,
}


# ======================================================================
# Agent 节点工厂
# ======================================================================


def _build_payload(key: str, state: OrchestrationState) -> Dict[str, Any]:
    """组装交给技能模块的输入（技能内部按需取用）。"""
    outputs = state.get("outputs") or {}
    payload: Dict[str, Any] = {
        "product": _product_of(state),
        "request": state.get("request") or {},
        "goal": state.get("goal"),
        "budget": _budget_of(state),
        "passIndex": int(state.get("passes") or 0),
        "upstream": {
            upstream_key: capabilities.public_view(
                (outputs.get(upstream_key) or {}).get("data") or {}
            )
            for upstream_key in AGENT_BY_KEY[key].inputs
            if upstream_key.startswith("outputs.")
        },
    }
    return payload


def make_agent_node(key: str):
    """生成某个 Agent 的图节点函数。"""
    spec = AGENT_BY_KEY[key]
    local_impl = _LOCAL_IMPLS[key]

    def _node_impl(state: OrchestrationState) -> Dict[str, Any]:
        started = time.perf_counter()
        context = state.get("context") or {}
        payload = _build_payload(key, state)

        skill_result = capabilities.call_skill(spec.skill, payload, context)
        if skill_result and isinstance(skill_result.get("data"), dict):
            data = capabilities.public_view(skill_result["data"])
            summary = skill_result.get("summary") or ""
            source = skill_result.get("source") or "skill"
            tools_used = list(skill_result.get("tools") or spec.tools)
            skill_name = skill_result.get("skill") or spec.skill
        else:
            data, summary, tools_used = local_impl(state)
            source = "deterministic"
            skill_name = spec.skill

        latency = int((time.perf_counter() - started) * 1000)
        pass_index = int(state.get("passes") or 0)
        output = {
            "agent": key,
            "agentId": spec.agent_id,
            "node": spec.node,
            "title": spec.name,
            "summary": summary,
            "data": data,
            "source": source,
            "skill": skill_name,
            "tools": tools_used,
            "latencyMs": latency,
            "passIndex": pass_index,
        }
        used_llm = source == "llm"
        event = _event(
            "agent.end",
            agent=key,
            node=spec.node,
            title=spec.name,
            summary=summary,
            source=source,
            latencyMs=latency,
            nodeName=spec.node,
            step=int(state.get("steps") or 0),
        )
        return {
            "outputs": {key: output},
            "completed": [key],
            "events": [event],
            "llm_used": bool(state.get("llm_used")) or used_llm,
        }

    def node(state: OrchestrationState) -> Dict[str, Any]:
        """带追踪的 Agent 节点（图节点入口）。"""
        with node_span(spec.node, agent=key, title=spec.name):
            return _node_impl(state)

    node.__name__ = f"{key}_agent_node"
    node.__doc__ = f"{spec.name} 节点：{spec.description}"
    return node


AGENT_NODE_FUNCS: Dict[str, Callable[[OrchestrationState], Dict[str, Any]]] = {
    spec.key: make_agent_node(spec.key) for spec in AGENT_SPECS
}


__all__ = [
    "supervisor_node",
    "route_supervisor",
    "make_agent_node",
    "AGENT_NODE_FUNCS",
    "SUPERVISOR_NODE",
    "END",
]
