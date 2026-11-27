"""Harness 编排状态（LangGraph StateGraph 的状态 Schema）。

设计约定：
- 所有字段 `total=False`，节点只返回「增量更新」，由 reducer 合并进全局状态；
- `events` / `errors` / `completed` 用 `operator.add` 追加，避免节点之间互相覆盖；
- `outputs` 用自定义 `merge_dict` reducer，允许多轮/并发节点分别写入各自结果；
- 其余控制位（next_agent / pending / steps / passes）使用默认「后写覆盖」语义。

状态对象只放可序列化的基础类型（dict / list / str / int / bool），
不持有数据库会话、客户端等不可序列化对象 —— 便于接入 checkpoint、持久化与回放。
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, Dict, List, TypedDict


def merge_dict(left: Dict[str, Any], right: Dict[str, Any]) -> Dict[str, Any]:
    """字典合并 reducer：`{**left, **right}`（后续节点写入同名 key 时覆盖）。"""
    merged: Dict[str, Any] = dict(left or {})
    merged.update(right or {})
    return merged


class AgentOutput(TypedDict, total=False):
    """单个 Agent 节点的结构化产出。"""

    agent: str  # Agent key：interest / creative / selection / bidding
    agentId: str  # 与数据库 agents 表对应的 ID
    node: str  # 图节点名
    title: str  # 展示标题
    summary: str  # 一句话结论
    data: Dict[str, Any]  # 结构化结果正文
    source: str  # llm / deterministic（本次结论由谁生成）
    skill: str  # 实际执行的技能名
    tools: List[str]  # 本次调用到的工具名
    latencyMs: int  # 节点耗时
    passIndex: int  # 第几轮执行（优化回路可能重跑）


class OrchestrationState(TypedDict, total=False):
    """四大 Agent + supervisor 的共享编排状态。"""

    run_id: str  # 本次编排运行 ID
    goal: str  # 投放目标：conversion / awareness / roi ...
    mode: str  # 编排模式：full / audience / creative / selection / bidding
    request: Dict[str, Any]  # 原始请求参数（商品、预算、目标等）
    context: Dict[str, Any]  # 运行时上下文（商品快照、候选商品池等，由调用方注入）

    order: List[str]  # supervisor 生成的执行计划（拓扑顺序）
    pending: List[str]  # 尚未执行的节点队列（supervisor 独占维护）
    next_agent: str  # 下一步路由目标（节点名或 __end__）
    completed: Annotated[
        List[str], operator.add
    ]  # 已执行节点日志（保留重复，反映实际轮次）
    skipped: List[str]  # 被跳过的节点

    outputs: Annotated[Dict[str, AgentOutput], merge_dict]  # 各 Agent 结构化产出
    events: Annotated[List[Dict[str, Any]], operator.add]  # 时间线事件（前端可视化用）
    errors: Annotated[List[str], operator.add]  # 运行期错误

    steps: int  # 已执行的 supervisor 调度步数
    max_steps: int  # 调度步数上限（防御性护栏）
    passes: int  # 优化回路已进行的轮次
    finished: bool  # 编排是否结束
    llm_used: bool  # 本次运行是否有 Agent 用到大模型
