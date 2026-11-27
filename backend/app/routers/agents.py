"""Agent 管理接口。

Agent 能力由 app.harness 的 LangGraph 状态图编排（supervisor 模式）：
    GET  /api/agents        列出 Agent（数据库态，结构不变）
    POST /api/agents        启停 / 执行指定 Agent（action="run" 时返回单 Agent 编排结果）
    GET  /api/agents/graph  LangGraph 编排图拓扑（节点 / 边 / 工具 / 能力探测）
    POST /api/agents/run    按模式执行编排图，返回完整编排结果

编排上下文（商品 / 候选池）由本层从数据库读出后注入，
工具层（harness/toolbox.py、app/mcp）保持纯函数、不直连数据库。
"""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.harness import graph_topology, run_orchestration
from app.models import Agent, Product
from app.schemas import AgentActionRequest, AgentRunRequest
from app.serializers import agent_public, product_public

router = APIRouter(prefix="/api/agents", tags=["agents"])

# 数据库里的 Agent.type -> 编排图 mode（run 时只跑该 Agent 对应的节点）
AGENT_TYPE_TO_MODE = {
    "interest": "audience",
    "creative": "creative",
    "product": "selection",
    "bidding": "bidding",
}


def _orchestration_context(db: Session, product_id: Optional[str]) -> Dict[str, Any]:
    """把数据库商品注入编排上下文（工具层不直连数据库，数据由 API 层注入）。"""
    catalog = [product_public(p) for p in db.query(Product).limit(20).all()]
    product = None
    if product_id:
        row = db.query(Product).filter(Product.id == product_id).first()
        if row:
            product = product_public(row)
    if product is None and catalog:
        product = catalog[0]
    return {"product": product, "catalog": catalog}


def _build_request(
    product_id: Optional[str],
    budget: Optional[float],
    goal: Optional[str],
    *,
    optimize: bool = False,
    target_roi: Optional[float] = None,
) -> Dict[str, Any]:
    request: Dict[str, Any] = {"goal": goal or "conversion"}
    if product_id:
        request["productId"] = product_id
    if budget is not None:
        request["budget"] = budget
    if optimize:
        request["optimize"] = True
        if target_roi is not None:
            request["targetRoi"] = target_roi
    return request


@router.get("")
def list_agents(db: Session = Depends(get_db)):
    agents = db.query(Agent).all()
    return {"success": True, "data": [agent_public(a) for a in agents]}


@router.get("/graph")
def agents_graph():
    """LangGraph 编排图拓扑（供前端展示编排链路与能力探测结果）。"""
    return {"success": True, "data": graph_topology()}


@router.post("/run")
def run_agents(body: AgentRunRequest, db: Session = Depends(get_db)):
    """按模式执行编排图：supervisor 调度 → 各 Agent 产出 → 汇总结果。"""
    context = _orchestration_context(db, body.productId)
    request = _build_request(
        body.productId,
        body.budget,
        body.goal,
        optimize=body.optimize,
        target_roi=body.targetRoi,
    )
    result = run_orchestration(
        request,
        context,
        mode=body.mode,
        agents=body.agents,
        skip=body.skip,
        max_steps=body.maxSteps,
    )
    return {"success": True, "data": result}


@router.post("")
def agent_action(body: AgentActionRequest, db: Session = Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == body.agentId).first()
    if not agent:
        return {"success": False, "error": "Agent 不存在"}

    # 同步状态到数据库（start -> running, stop -> idle）
    if body.action == "start":
        agent.status = "running"
        db.commit()
    elif body.action == "stop":
        agent.status = "idle"
        db.commit()

    message = {
        "start": f'Agent "{agent.name}" 已启动',
        "stop": f'Agent "{agent.name}" 已停止',
        "run": f'Agent "{agent.name}" 已完成一次编排执行',
    }.get(body.action, "操作已执行")

    payload: Dict[str, Any] = {
        "agentId": body.agentId,
        "action": body.action,
        "message": message,
    }

    # action="run"：经 Harness 编排图执行该 Agent（mode 由其 type 决定）
    if body.action == "run":
        context = _orchestration_context(db, body.productId)
        request = _build_request(body.productId, body.budget, body.goal)
        payload["orchestration"] = run_orchestration(
            request,
            context,
            mode=AGENT_TYPE_TO_MODE.get(agent.type or ""),
            max_steps=body.maxSteps,
        )

    return {"success": True, "data": payload}
