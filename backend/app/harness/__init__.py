"""Harness —— 基于 LangGraph 状态图的四 Agent 编排层。

目录职责：
    state.py        编排状态 Schema（reducer 约定）
    registry.py     节点注册表（Agent ↔ 技能 ↔ 提示词 ↔ 工具 ↔ 数据库 Agent）
    toolbox.py      内置工具集（数据访问 + 领域计算，无外部依赖）
    capabilities.py 能力探测层（软依赖 prompts / skills / mcp，缺失自动降级）
    tracing.py      运行追踪（span / 耗时 / 计数）
    nodes.py        supervisor + 4 个 Agent 节点
    graph.py        LangGraph StateGraph 构建与拓扑描述
    runner.py       执行入口（langgraph / builtin 双引擎）

对外用法：
    from app.harness import run_orchestration, graph_topology
    result = run_orchestration({"budget": 5000, "mode": "full"}, {"product": {...}, "catalog": [...]})
"""

from app.harness.capabilities import capability_report, reset_probes
from app.harness.graph import (
    LANGGRAPH_AVAILABLE,
    build_graph,
    get_graph,
    graph_topology,
    langgraph_version,
)
from app.harness.registry import (
    AGENT_BY_KEY,
    AGENT_SPECS,
    END,
    SUPERVISOR_NODE,
    node_name,
)
from app.harness.runner import (
    build_initial_state,
    iter_orchestration,
    orchestration_result,
    run_orchestration,
)
from app.harness.state import OrchestrationState

__all__ = [
    "AGENT_BY_KEY",
    "AGENT_SPECS",
    "END",
    "LANGGRAPH_AVAILABLE",
    "OrchestrationState",
    "SUPERVISOR_NODE",
    "build_graph",
    "build_initial_state",
    "capability_report",
    "get_graph",
    "graph_topology",
    "iter_orchestration",
    "langgraph_version",
    "node_name",
    "orchestration_result",
    "reset_probes",
    "run_orchestration",
]
