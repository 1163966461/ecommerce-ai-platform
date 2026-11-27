"""API 冒烟测试（14 个分组 / 30 条断言，含 LangGraph 编排与系统能力接口）。

运行方式（默认使用 SQLite 内存库，无需安装 MySQL）：
    cd backend
    set DATABASE_URL=sqlite:///./test.db
    python -m tests.smoke_test
"""

import os
import sys
import tempfile

# 必须在导入 app 之前设置，否则会连 MySQL
# 每次运行使用独立的临时数据库，避免历史数据干扰断言
if "DATABASE_URL" not in os.environ:
    _tmp_db = os.path.join(tempfile.gettempdir(), f"kwai_smoke_{os.getpid()}.db")
    os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db}"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

# 使用 with 触发 lifespan（建表 + 种子数据）
client = TestClient(app)
client.__enter__()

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


# 1. 商品列表
r = client.get("/api/products")
check(
    "GET /api/products 返回 6 个商品",
    r.status_code == 200 and len(r.json()["data"]) == 6,
)

# 2. 商品详情
r = client.get("/api/products?id=p001")
check(
    "GET /api/products?id=p001",
    r.status_code == 200 and r.json()["data"]["name"].startswith("快手精选"),
)

# 3. 商品不存在
r = client.get("/api/products?id=not-exist")
check("GET /api/products 不存在的商品返回 error", r.json().get("error") == "商品不存在")

# 4. 类目筛选
r = client.get("/api/products?category=数码配件")
check("GET /api/products?category=数码配件 只返回 1 个", len(r.json()["data"]) == 1)

# 5. 商品对比
r = client.post("/api/products", json={"ids": ["p001", "p002"]})
d = r.json()["data"]
check(
    "POST /api/products 对比结果包含维度与评分",
    d["dimensions"] == ["性价比", "品质", "口碑", "销量", "售后"]
    and "p001" in d["scores"],
)

# 6. 对比参数校验
r = client.post("/api/products", json={"ids": ["p001"]})
check(
    "POST /api/products 单个商品返回 error",
    r.json().get("error") == "至少选择2件商品进行对比",
)

# 7. AI 对话（推荐）
r = client.post("/api/chat", json={"message": "推荐一款耳机"})
d = r.json()["data"]
check(
    "POST /api/chat 推荐消息带商品卡片",
    d["role"] == "assistant" and len(d["productRecommendations"]) == 3,
)

# 8. 评价分析
r = client.get("/api/reviews?productId=p001")
d = r.json()["data"]
check(
    "GET /api/reviews 返回评价与真实统计口径的 AI 分析",
    len(d["reviews"]) == 12
    and d["analysis"]["total"] == 12
    and d["analysis"]["positive"] == 66
    and d["analysis"]["positive"] + d["analysis"]["negative"] + d["analysis"]["neutral"]
    == 100,
)

# 9. 降价提醒列表 + 创建
r = client.get("/api/price-alerts")
check("GET /api/price-alerts 返回 2 条提醒", len(r.json()["data"]) == 2)
r = client.post("/api/price-alerts", json={"productId": "p002", "targetPrice": 499})
d = r.json()["data"]
check(
    "POST /api/price-alerts 创建提醒",
    d["status"] == "active" and d["targetPrice"] == 499,
)

# 10. Agent 列表与操作
r = client.get("/api/agents")
check("GET /api/agents 返回 4 个 Agent", len(r.json()["data"]) == 4)
r = client.post("/api/agents", json={"agentId": "agent-003", "action": "start"})
check("POST /api/agents 启动 Agent", r.json()["data"]["message"].find("已启动") > 0)

# 11. 投放计划 + 一键推广
r = client.get("/api/campaigns")
check("GET /api/campaigns 返回 2 个计划", len(r.json()["data"]) == 2)
r = client.post("/api/promote", json={"productId": "p001", "budget": 2000})
d = r.json()["data"]
check(
    "POST /api/promote 创建任务（5 步全部真实完成）",
    d["status"] == "completed"
    and d["totalSteps"] == 5
    and len(d["steps"]) == 5
    and all(s["status"] == "completed" and s.get("result") for s in d["steps"]),
)
check(
    "POST /api/promote 返回可落地的投放计划",
    bool(d["result"])
    and d["result"]["budget"] == 2000
    and d["result"]["targetAudience"]["estimatedReach"] > 0
    and d["result"]["metrics"]["roi"] > 0
    and len(d["result"]["agentResults"]) == 4,
)
task_id = d["id"]
r = client.get(f"/api/promote?taskId={task_id}")
check("GET /api/promote?taskId 查询任务", r.json()["data"]["id"] == task_id)

# 12. 首页统计（真实聚合，与投放计划指标口径一致）
r = client.get("/api/campaigns")
campaign_gmv = sum(c["metrics"]["gmv"] for c in r.json()["data"])
r = client.get("/api/dashboard/stats")
stats = r.json()["data"]
check(
    "GET /api/dashboard/stats 总 GMV 与投放计划真实指标一致",
    stats["totalGMV"] > 0 and stats["totalGMV"] == campaign_gmv,
)
check(
    "GET /api/dashboard/stats 趋势 / 漏斗 / 受众 / 动态均由后端聚合",
    len(stats["gmvTrend"]["values"]) >= 2
    and len(stats["gmvTrend"]["labels"]) == len(stats["gmvTrend"]["values"])
    and len(stats["ctrTrend"]["values"]) >= 2
    and len(stats["funnel"]) == 4
    and stats["funnel"][0]["value"] > stats["funnel"][-1]["value"]
    and len(stats["audience"]["age"]) >= 3
    and len(stats["activities"]) >= 1
    and len(stats["keyMetrics"]) >= 4
    and len(stats["deltas"]) >= 4,
)

# 13. LangGraph 编排：图拓扑 + 编排执行
r = client.get("/api/agents/graph")
topo = r.json()["data"]
check(
    "GET /api/agents/graph 返回 supervisor 编排拓扑",
    r.status_code == 200
    and topo["pattern"] == "supervisor"
    and [n["node"] for n in topo["nodes"]]
    == [
        "supervisor",
        "interest_agent",
        "creative_agent",
        "selection_agent",
        "bidding_agent",
    ]
    and {"entry", "conditional", "loop"} <= {e["kind"] for e in topo["edges"]},
    str([n.get("node") for n in topo.get("nodes") or []]),
)
check(
    "拓扑含三个可选模块能力探测（prompts / skills / mcp）",
    set(topo["capabilities"]) == {"prompts", "skills", "mcp"}
    and all(topo["capabilities"].values()),
    str(topo.get("capabilities")),
)
check(
    "拓扑暴露工具清单与 MCP 段",
    len(topo["tools"]) >= 6 and topo["mcp"]["protocolVersion"] == "2024-11-05",
    str(len(topo.get("tools") or [])),
)

r = client.post(
    "/api/agents/run",
    json={"productId": "p001", "budget": 5000, "goal": "conversion", "mode": "full"},
)
res = r.json()["data"]
check(
    "POST /api/agents/run 全量模式四 Agent 依次产出",
    r.status_code == 200
    and res["status"] == "completed"
    and res["completed"] == ["interest", "creative", "selection", "bidding"],
    str(res.get("completed")),
)
check(
    "编排结果经技能执行并带工具清单",
    all(a.get("source") == "skill" and a.get("tools") for a in res["agents"]),
    str([(a.get("agent"), a.get("source")) for a in res.get("agents", [])]),
)

r = client.post("/api/agents/run", json={"mode": "bidding"})
check(
    "POST /api/agents/run 支持按模式执行（bidding 恰好三个节点）",
    r.json()["data"]["completed"] == ["interest", "selection", "bidding"],
    str(r.json()["data"].get("completed")),
)

r = client.post("/api/agents/run", json={"agents": ["bidding"]})
check(
    "POST /api/agents/run 支持显式指定 Agent 列表",
    r.json()["data"]["completed"] == ["bidding"],
    str(r.json()["data"].get("completed")),
)

r = client.post("/api/agents", json={"agentId": "agent-002", "action": "run"})
d = r.json()["data"]
check(
    "POST /api/agents action=run 经 Harness 执行该 Agent",
    d["action"] == "run"
    and d["orchestration"]["status"] == "completed"
    and d["orchestration"]["completed"] == ["interest", "creative"],
    str(d)[:200],
)

# 14. 系统能力只读接口
r = client.get("/api/system/capabilities")
d = r.json()["data"]
check(
    "GET /api/system/capabilities 三模块均可用",
    all(d["capabilities"].values())
    and d["prompts"]["templates"] == 13
    and d["skills"]["skills"] == 4
    and d["mcp"]["toolCount"] == 7,
    str(d)[:200],
)

r = client.get("/api/system/prompts?module=ad_center")
d = r.json()["data"]
check(
    "GET /api/system/prompts 可按模块过滤（ad_center 四个模板）",
    len(d["templates"]) == 4,
    str([t.get("name") for t in d["templates"]]),
)

r = client.get("/api/system/tools")
check("GET /api/system/tools 返回 7 个工具", r.json()["data"]["count"] == 7)

r = client.get("/api/system/skills")
d = r.json()["data"]
check(
    "GET /api/system/skills 返回技能与 Agent 映射",
    len(d["skills"]) == 4
    and d["agentMapping"]["audience_analysis"] == "interest"
    and d["agentMapping"]["bid_optimization"] == "bidding",
    str(d["agentMapping"]),
)

print(f"\n结果: {PASS} 通过, {FAIL} 失败")
sys.exit(1 if FAIL else 0)
