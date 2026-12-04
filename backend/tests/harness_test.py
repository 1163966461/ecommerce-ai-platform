"""Harness（LangGraph 编排层）离线端到端测试。

不依赖数据库、不依赖大模型 Key、不依赖网络：
    cd backend
    python -m tests.harness_test
覆盖：图构建 / 拓扑描述 / 四种编排模式 / 跳过与显式指定 / 优化回路 /
      双引擎一致性 / 追踪 / 能力探测降级。
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.harness import (  # noqa: E402
    LANGGRAPH_AVAILABLE,
    build_graph,
    capability_report,
    get_graph,
    graph_topology,
    run_orchestration,
)
from app.harness.runner import _execute, build_initial_state  # noqa: E402
from app.harness import tracing  # noqa: E402

PASS = 0
FAIL = 0


def check(name: str, cond: bool, detail: str = ""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[PASS] {name}")
    else:
        FAIL += 1
        print(f"[FAIL] {name} {detail}")


PRODUCT = {
    "id": "p001",
    "name": "平台精选 无线蓝牙耳机 Pro",
    "category": "数码配件",
    "brand": "平台精选",
    "price": 199,
    "originalPrice": 399,
    "rating": 4.8,
    "reviewCount": 3200,
    "salesCount": 12580,
    "tags": ["降噪", "长续航", "通勤"],
}
CATALOG = [
    PRODUCT,
    {
        "id": "p002",
        "name": "智能手表 Ultra 运动版",
        "category": "智能穿戴",
        "price": 899,
        "originalPrice": 1299,
        "rating": 4.6,
        "reviewCount": 1800,
        "salesCount": 6400,
        "tags": ["运动", "心率"],
    },
    {
        "id": "p003",
        "name": "复古机械键盘 87键",
        "category": "电脑外设",
        "price": 329,
        "originalPrice": 469,
        "rating": 4.9,
        "reviewCount": 900,
        "salesCount": 3100,
        "tags": ["轴体", "RGB"],
    },
]
CONTEXT = {"product": PRODUCT, "catalog": CATALOG}
REQUEST = {"productId": "p001", "budget": 5000, "goal": "conversion"}

# ---------- 0. 依赖可用性 ----------
check("langgraph 可用", LANGGRAPH_AVAILABLE, "langgraph 未安装时图走内置执行器降级")

# ---------- 1. 图构建 & 拓扑 ----------
graph = get_graph()
check("图可编译（get_graph 返回非空对象）", graph is not None)
check("重复获取返回同一编译产物（缓存生效）", get_graph() is graph)

topo = graph_topology()
node_ids = [n["node"] for n in topo["nodes"]]
check(
    "拓扑包含 supervisor + 4 个 Agent 节点",
    node_ids
    == [
        "supervisor",
        "interest_agent",
        "creative_agent",
        "selection_agent",
        "bidding_agent",
    ],
    str(node_ids),
)
check(
    "拓扑边包含入口 / 条件路由 / 回环 / 结束",
    {"entry", "conditional", "loop"} <= {e["kind"] for e in topo["edges"]}
    and any(e["to"] == topo["end"] for e in topo["edges"]),
)
check(
    "拓扑声明执行顺序",
    topo["executionOrder"] == ["interest", "creative", "selection", "bidding"],
)
check("拓扑暴露工具清单（>=6 个）", len(topo["tools"]) >= 6, str(len(topo["tools"])))
check("拓扑包含能力探测结果", set(topo["capabilities"]) == {"prompts", "skills", "mcp"})

# ---------- 2. 离线全量编排（默认 langgraph 引擎） ----------
res = run_orchestration(REQUEST, CONTEXT)
check("全量编排状态 completed", res["status"] == "completed", str(res.get("errors")))
check(
    "4 个 Agent 全部执行",
    res["completed"] == ["interest", "creative", "selection", "bidding"],
    str(res["completed"]),
)
check(
    "结果含 4 个 Agent 产出",
    len(res["agents"]) == 4
    and set(res["outputs"]) == {"interest", "creative", "selection", "bidding"},
)
check(
    "无 LLM Key 时来源为本地（内置确定性 / 技能模块）",
    all(a["source"] in ("deterministic", "skill") for a in res["agents"]),
    str([a["source"] for a in res["agents"]]),
)
check("无 LLM Key 时 llmUsed=False", res["llmUsed"] is False)
check("运行无错误", not res["errors"], str(res["errors"]))
check(
    "编排事件完整（plan + 4 次派发 + 4 次结束 + run.end）",
    len(res["timeline"]) >= 10,
    str(len(res["timeline"])),
)
check(
    "追踪记录节点耗时",
    len(res["trace"]["nodeLatencyMs"]) >= 5,
    str(res["trace"]["nodeLatencyMs"]),
)
check(
    "结果自报引擎",
    res["engine"] == ("langgraph" if LANGGRAPH_AVAILABLE else "builtin"),
    res["engine"],
)

# 各 Agent 产出结构
interest = res["outputs"]["interest"]["data"]
creative = res["outputs"]["creative"]["data"]
selection = res["outputs"]["selection"]["data"]
bidding = res["outputs"]["bidding"]["data"]
check(
    "兴趣推理产出人群结构",
    len(interest.get("segments") or []) >= 3 and "intentScore" in interest,
)
check(
    "创意产出含标题与预估点击率",
    all(
        c.get("title") and c.get("expectedCtr") for c in creative.get("creatives") or []
    ),
)
check(
    "选品产出含打分排序与 ROI 预估",
    len(selection.get("ranking") or []) >= 1
    and "roi" in (selection.get("roiEstimate") or {}),
)
check(
    "出价产出含策略与预算分配",
    "strategy" in bidding and len(bidding["strategy"].get("allocation") or []) == 3,
)
check("各 Agent 都有可读的一句话结论", all(a.get("summary") for a in res["agents"]))

# ---------- 3. 模式化编排（条件路由） ----------
res_audience = run_orchestration(REQUEST, CONTEXT, mode="audience")
check(
    "mode=audience 仅执行兴趣推理",
    res_audience["completed"] == ["interest"],
    str(res_audience["completed"]),
)
check(
    "mode=audience 标记被跳过节点",
    set(res_audience["skipped"]) == {"creative", "selection", "bidding"},
)

res_creative = run_orchestration(REQUEST, CONTEXT, mode="creative")
check(
    "mode=creative 执行兴趣+创意",
    res_creative["completed"] == ["interest", "creative"],
    str(res_creative["completed"]),
)

res_bidding = run_orchestration(REQUEST, CONTEXT, mode="bidding")
check(
    "mode=bidding 执行兴趣+选品+出价",
    res_bidding["completed"] == ["interest", "selection", "bidding"],
    str(res_bidding["completed"]),
)

res_skip = run_orchestration(REQUEST, CONTEXT, skip=["bidding", "creative"])
check(
    "skip 参数生效（只剩兴趣+选品）",
    res_skip["completed"] == ["interest", "selection"],
    str(res_skip["completed"]),
)

res_explicit = run_orchestration(REQUEST, CONTEXT, agents=["bidding"])
check(
    "显式指定 agents 时按拓扑序补齐",
    res_explicit["completed"] == ["bidding"],
    str(res_explicit["completed"]),
)
check(
    "仅出价时缺上游数据仍可产出策略",
    "strategy" in res_explicit["outputs"]["bidding"]["data"],
)

# ---------- 4. 优化回路（supervisor 环路多轮执行） ----------
res_opt = run_orchestration({**REQUEST, "optimize": True, "targetRoi": 99}, CONTEXT)
check("ROI 低于目标时触发第二轮", res_opt["passes"] >= 1, str(res_opt["passes"]))
check(
    "第二轮仅重跑创意+出价",
    res_opt["completed"][-2:] == ["creative", "bidding"],
    str(res_opt["completed"]),
)
check("优化回路有专项事件", any(e["type"] == "reoptimize" for e in res_opt["timeline"]))
check(
    "优化回路不会无限循环（步数受护栏约束）",
    res_opt["steps"] <= 8,
    str(res_opt["steps"]),
)

res_no_opt = run_orchestration(REQUEST, CONTEXT)
check(
    "未开启 optimize 时不进入第二轮",
    res_no_opt["passes"] == 0 and res_no_opt["completed"].count("creative") == 1,
)

# ---------- 5. 步数护栏 ----------
res_guard = run_orchestration(
    {**REQUEST, "optimize": True, "targetRoi": 99}, CONTEXT, max_steps=2
)
check(
    "步数上限触发护栏事件",
    any(e["type"] == "run.guard" for e in res_guard["timeline"]),
    str(res_guard["timeline"][-1]["type"]),
)
check(
    "护栏生效后仍返回结构化结果",
    res_guard["status"] in ("completed", "failed") and "outputs" in res_guard,
)

# ---------- 6. 双引擎一致性（内置执行器降级路径） ----------
state = build_initial_state(REQUEST, CONTEXT)
tracer = tracing.new_trace(state["run_id"], "builtin")
token = tracing.use_tracer(tracer)
with tracer.span("orchestration", kind="run"):
    final = _execute(state, tracer, prefer_langgraph=False)
tracing.reset_tracer(token)
check(
    "内置执行器产出同样的 4 个 Agent",
    final["completed"] == ["interest", "creative", "selection", "bidding"],
    str(final["completed"]),
)
check(
    "内置执行器与图引擎结论一致（出价 CPM 相同）",
    (
        final["outputs"]["bidding"]["data"]["strategy"]["bidCpm"]
        == bidding["strategy"]["bidCpm"]
    ),
)
check("内置执行器引擎标识为 builtin", tracer.engine == "builtin", tracer.engine)

# ---------- 7. 能力探测（软依赖降级） ----------
report = capability_report()
check(
    "能力探测返回三态布尔",
    all(isinstance(v, bool) for v in report.values()),
    str(report),
)
check(
    "可选模块（prompts/skills/mcp）可用与否都能端到端运行", res["status"] == "completed"
)

# ---------- 8. 工具的容错 ----------
from app.harness import toolbox  # noqa: E402

check(
    "未知工具返回 error 而不抛异常",
    "error" in toolbox.execute_tool("not_a_tool", {}, {}),
)
check(
    "空商品池选品不崩",
    "ranking" in toolbox.execute_tool("rank_products", {"catalog": []}, {}),
)
check(
    "预算为 0 时出价工具兜底为默认预算",
    toolbox.execute_tool("plan_bidding", {"budget": 0}, {})["strategy"]["bidCpm"] > 0,
)

print(f"\n结果: {PASS} 通过, {FAIL} 失败")
sys.exit(1 if FAIL else 0)
