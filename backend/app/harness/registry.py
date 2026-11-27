"""Harness 节点注册表。

把「图节点 / 数据库 Agent / 技能 / 提示词 / 工具」四者的对应关系集中登记，
图构建、API 层、前端拓扑展示都从这里取数据，避免多处硬编码。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Tuple

# ---------- 全局常量 ----------

SUPERVISOR_NODE = "supervisor"
END = "__end__"


# 各 Agent 的节点名（图节点名 = "{key}_agent"）
def node_name(key: str) -> str:
    return f"{key}_agent"


@dataclass(frozen=True)
class AgentSpec:
    """一个投放 Agent 的静态描述。"""

    key: str  # 编排内部标识
    agent_id: str  # 数据库 agents 表主键
    name: str  # 展示名
    type: str  # 与前端 AgentType 对齐
    role: str  # 角色定位（用于提示词与展示）
    description: str
    skill: str  # 归属技能（app/skills 注册名）
    prompt: str  # 归属提示词模板名（app/prompts 注册名）
    tools: Tuple[str, ...]  # 依赖的工具（harness toolbox / MCP）
    inputs: Tuple[str, ...]  # 依赖的上游状态键
    outputs: Tuple[str, ...]  # 写入的状态键（除 outputs/completed/events 外）
    order: int  # 默认拓扑顺序

    @property
    def node(self) -> str:
        return node_name(self.key)

    def public(self) -> Dict[str, Any]:
        d = asdict(self)
        d["node"] = self.node
        d["tools"] = list(self.tools)
        d["inputs"] = list(self.inputs)
        d["outputs"] = list(self.outputs)
        return d


AGENT_SPECS: Tuple[AgentSpec, ...] = (
    AgentSpec(
        key="interest",
        agent_id="agent-001",
        name="用户兴趣推理 Agent",
        type="interest",
        role="受众分析专家",
        description="基于商品特征与历史行为，推理目标受众的兴趣偏好、消费意图与人群结构",
        skill="audience_analysis",
        prompt="ad_center.interest",
        tools=("build_audience", "category_benchmark"),
        inputs=("request", "context"),
        outputs=("audience",),
        order=1,
    ),
    AgentSpec(
        key="creative",
        agent_id="agent-002",
        name="创意 Agent",
        type="creative",
        role="创意策划专家",
        description="基于受众画像生成广告标题、文案与投放角度，并预估点击率",
        skill="creative_generation",
        prompt="ad_center.creative",
        tools=("generate_creatives", "category_benchmark"),
        inputs=("request", "context", "outputs.interest"),
        outputs=("creative",),
        order=2,
    ),
    AgentSpec(
        key="selection",
        agent_id="agent-003",
        name="选品 Agent",
        type="product",
        role="电商选品分析师",
        description="对候选商品池打分排序，输出最优投放商品组合与 ROI 预估",
        skill="product_selection",
        prompt="ad_center.selection",
        tools=("get_products", "rank_products", "estimate_roi"),
        inputs=("request", "context"),
        outputs=("selection",),
        order=3,
    ),
    AgentSpec(
        key="bidding",
        agent_id="agent-004",
        name="出价决策 Agent",
        type="bidding",
        role="竞价优化师",
        description="结合预算、竞争度与预期转化，给出出价、预算分配与放量节奏",
        skill="bid_optimization",
        prompt="ad_center.bidding",
        tools=("category_benchmark", "estimate_roi", "plan_bidding"),
        inputs=("request", "context", "outputs.selection", "outputs.interest"),
        outputs=("bidding",),
        order=4,
    ),
)

AGENT_BY_KEY: Dict[str, AgentSpec] = {s.key: s for s in AGENT_SPECS}
DEFAULT_ORDER: Tuple[str, ...] = tuple(
    s.key for s in sorted(AGENT_SPECS, key=lambda s: s.order)
)

# 编排模式 -> 执行计划（supervisor 的静态路由表）
MODE_PLANS: Dict[str, Tuple[str, ...]] = {
    "full": DEFAULT_ORDER,
    "audience": ("interest",),
    "creative": ("interest", "creative"),
    "selection": ("interest", "selection"),
    "bidding": ("interest", "selection", "bidding"),
}

DEFAULT_MODE = "full"
DEFAULT_MAX_STEPS = 8

# 优化回路：第二轮只重跑「创意 + 出价」
REOPTIMIZE_PLAN: Tuple[str, ...] = ("creative", "bidding")


def plan_for(
    mode: str, agents: List[str] | None = None, skip: List[str] | None = None
) -> List[str]:
    """根据模式/显式指定/跳过项，生成执行计划（保持拓扑顺序）。"""
    if agents:
        picked = [k for k in agents if k in AGENT_BY_KEY]
        if not picked:
            picked = list(MODE_PLANS.get(DEFAULT_MODE, DEFAULT_ORDER))
        plan = sorted(picked, key=lambda k: AGENT_BY_KEY[k].order)
    else:
        mode_key = (mode or DEFAULT_MODE).lower()
        plan = list(MODE_PLANS.get(mode_key, DEFAULT_ORDER))
    if skip:
        skip_set = {k for k in skip if k in AGENT_BY_KEY}
        plan = [k for k in plan if k not in skip_set]
    return plan
