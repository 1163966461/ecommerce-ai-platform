"""可选模块（prompts / skills / mcp）离线测试。

不依赖数据库、不依赖大模型 Key、不依赖网络：
    cd backend
    python -m tests.modules_test

随各模块落地逐步扩展；本文件当前覆盖 prompt 模块（版本化注册表 + 工具 schema）、
skill 模块（四个能力技能 + 图内执行）与 mcp 模块（协议 / 内置服务器 / 工具通道 /
LangGraph 工具节点桥接 + 外部服务器声明），并校验它们与业务调用点、Harness
能力探测层的集成。
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app.prompts as prompts_mod  # noqa: E402
from app.prompts import (  # noqa: E402
    PROMPTS,
    TOOL_DEFINITIONS,
    get_template,
    get_tool,
    list_prompts,
    prompt_stats,
    render_prompt,
    render_system,
    render_user,
    tool_names,
)
from app.prompts.registry import _version_key, render_text  # noqa: E402
from app.harness.capabilities import (  # noqa: E402
    capability_report,
    render_prompt as cap_render_prompt,
    reset_probes,
)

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


print("=" * 62)
print("prompts 模块：注册表")
print("=" * 62)

# ---------- 1. 注册表完整性 ----------
stats = prompt_stats()
check("注册表可列出全部模板（13 个）", stats["templates"] == 13, str(stats))
check("注册表版本数正确（18 个）", stats["versions"] == 18, str(stats))
check(
    "模块归类完整（4 个模块）",
    stats["modules"]
    == ["ad_center", "promote", "review_analysis", "shopping_assistant"],
    str(stats["modules"]),
)

names = prompts_mod.prompt_names()
check(
    "四大 Agent 模板全部登记",
    all(
        f"ad_center.{k}" in names
        for k in ("interest", "creative", "selection", "bidding")
    ),
    str(names),
)
check(
    "一键推广 5 步模板全部登记", all(f"promote.step.{i}" in names for i in range(1, 6))
)

listed = list_prompts()
check(
    "list() 返回每条的可用版本与当前版本",
    all("versions" in i and "currentVersion" in i for i in listed),
)
by_name = {i["name"]: i for i in listed}
check(
    "ad_center.interest 有 2 个版本且当前为 v1.1.0",
    by_name["ad_center.interest"]["versions"] == ["v1.1.0", "v1.0.0"]
    and by_name["ad_center.interest"]["currentVersion"] == "v1.1.0",
    str(by_name["ad_center.interest"]),
)
check(
    "按模块过滤生效",
    all(i["module"] == "ad_center" for i in list_prompts("ad_center")),
)

# ---------- 2. 版本化渲染 ----------
r_current = render_prompt(
    "ad_center.interest",
    product="无线耳机",
    category="数码配件",
    goal="conversion",
    budget=5000,
)
r_old = render_prompt(
    "ad_center.interest",
    version="v1.0.0",
    product="无线耳机",
    category="数码配件",
    goal="conversion",
    budget=5000,
)
check("默认渲染取当前版本 v1.1.0", r_current["version"] == "v1.1.0")
check("可指定历史版本渲染 v1.0.0", r_old["version"] == "v1.0.0")
check(
    "数据约束版比基础版更长（多一段约束）",
    len(r_current["system"]) > len(r_old["system"]),
)
check(
    "渲染结果含变量替换后的内容",
    "无线耳机" in r_current["user"] and "5000" in r_current["user"],
)

PROMPTS.set_current("ad_center.interest", "v1.0.0")
check(
    "set_current 可回滚到历史版本",
    render_prompt("ad_center.interest")["version"] == "v1.0.0",
)
PROMPTS.set_current("ad_center.interest", "v1.1.0")
check(
    "回滚后可切回当前版本", render_prompt("ad_center.interest")["version"] == "v1.1.0"
)

# ---------- 3. 安全渲染 ----------
r_missing = render_prompt("review_analysis.user")
check(
    "缺少变量时不抛异常",
    isinstance(r_missing["user"], str) and len(r_missing["user"]) > 0,
)
check(
    "缺失变量被登记在 missing 中",
    r_missing["missing"] == ["reviews"],
    str(r_missing["missing"]),
)
check("缺失占位符原样保留", "{reviews}" in r_missing["user"])

r_ok = render_prompt("review_analysis.user", reviews="- [positive] 音质好")
check("补齐变量后 missing 为空", r_ok["missing"] == [])
check("字面花括号转义正确（JSON 结构未被破坏）", '"positive"' in r_ok["user"])
check("拼入的变量内容出现在渲染结果中", "音质好" in r_ok["user"])

check("非法格式串降级为原样返回", render_text("{bad", {}, set()) == "{bad")
check("空文本渲染为空串", render_text("", {}, set()) == "")

# ---------- 4. 版本排序 ----------
check(
    "版本号按数字段排序而非字符串",
    sorted(["v1.2.0", "v1.10.0"], key=_version_key) == ["v1.2.0", "v1.10.0"],
)

# ---------- 5. 与旧提示词等价（迁移不丢内容） ----------
OLD_SHOPPING = (
    "你是快手电商平台的 AI 购物助手，负责帮用户推荐商品、对比参数、"
    "分析评价、查看降价信息。回答要求：语气亲切专业；善用 Markdown 列表；"
    "不超过 150 字；不确定时如实说明。"
)
check(
    "购物助手 v1.0.0 与旧常量逐字一致",
    render_system("shopping_assistant.system", version="v1.0.0") == OLD_SHOPPING,
)
check(
    "购物助手当前版在旧文案基础上追加数据约束",
    render_system("shopping_assistant.system").startswith(OLD_SHOPPING)
    and "数据约束" in render_system("shopping_assistant.system"),
)
check(
    "评价分析 system 与旧常量一致",
    render_system("review_analysis.system")
    == "你只输出严格合法的 JSON，不要输出任何解释。",
)

OLD_STEP_PROMPTS = {
    1: "你是电商选品分析师，用一句话概括商品分析的输出结论，不超过 40 字。",
    2: "你是广告投放策略师，用一句话描述目标受众画像，不超过 40 字。",
    3: "你是创意策划，用一句话说明生成的创意方案要点，不超过 40 字。",
    4: "你是竞价优化师，用一句话给出出价与预算策略，不超过 40 字。",
    5: "你是投放运营，用一句话确认投放启动的结果，不超过 40 字。",
}
check(
    "一键推广 5 步角色提示与旧常量逐字一致",
    all(render_system(f"promote.step.{i}") == OLD_STEP_PROMPTS[i] for i in range(1, 6)),
)
old_step_user = (
    "推广商品：无线耳机。当前步骤：受众定位（推理最佳目标受众画像）。请给出结论。"
)
check(
    "一键推广 user 提示渲染与旧 .format 结果一致",
    render_user(
        "promote.step.user",
        product="无线耳机",
        step="受众定位",
        description="推理最佳目标受众画像",
    )
    == old_step_user,
)

old_analysis = (
    "你是电商评价分析师。请根据下面商品的所有用户评价，输出一份 JSON 格式的分析结果，"
    '结构必须为：{"positive": 数字, "negative": 数字, "neutral": 数字, '
    '"topPositive": [字符串数组], "topNegative": [字符串数组]}，'
    "其中 positive/negative/neutral 为好评/中评/差评占比（三个数相加为100），"
    "topPositive/topNegative 为好评与差评的高频关键词各 3-5 个。只输出 JSON，不要其他文字。"
    "\n\n评价内容：\n- [positive] 音质好"
)
check(
    "评价分析 user 渲染与旧 .format 结果逐字一致",
    render_user("review_analysis.user", reviews="- [positive] 音质好") == old_analysis,
)

# ---------- 6. 缺失模板的兜底 ----------
check(
    "render_system 模板不存在时返回 default",
    render_system("nope.nope", default="FB") == "FB",
)
check(
    "render_user 模板不存在时返回 default",
    render_user("nope.nope", default="FB") == "FB",
)
try:
    render_prompt("nope.nope")
    check("render_prompt 对未知模板抛 KeyError", False)
except KeyError:
    check("render_prompt 对未知模板抛 KeyError", True)

# ---------- 7. 工具 schema ----------
check("工具定义非空", len(TOOL_DEFINITIONS) >= 1)
check(
    "get_products 工具 schema 结构合法",
    get_tool("get_products")["type"] == "function"
    and get_tool("get_products")["function"]["name"] == "get_products"
    and "category" in get_tool("get_products")["function"]["parameters"]["properties"],
)
check(
    "Harness 7 个内置工具全部有 schema",
    set(tool_names())
    == {
        "get_products",
        "category_benchmark",
        "build_audience",
        "generate_creatives",
        "rank_products",
        "estimate_roi",
        "plan_bidding",
    },
    str(tool_names()),
)
check("未知工具返回 None", get_tool("no_such_tool") is None)

# ---------- 8. 与 Harness 能力探测层集成 ----------
reset_probes()
report = capability_report()
check("capability_report() 中 prompts 为 True", report["prompts"] is True, str(report))
piped = cap_render_prompt(
    "ad_center.bidding", product="P", benchmark="B", targetRoi=1.5, budget=1000
)
check(
    "capabilities.render_prompt 返回 (system, user) 二元组",
    isinstance(piped, tuple)
    and len(piped) == 2
    and "出价决策" in piped[0]
    and "1000" in piped[1],
)

# ---------- 9. 业务调用点已改走注册表 ----------
check(
    "旧 app/prompts.py 模块已删除（不再是模块常量）",
    not hasattr(prompts_mod, "SYSTEM_SHOPPING_ASSISTANT"),
)
check(
    "旧模块常量 GET_PRODUCTS_TOOL 已由 get_tool 取代",
    not hasattr(prompts_mod, "GET_PRODUCTS_TOOL"),
)

from app.services import chat_core  # noqa: E402

check("业务调用点仍可正常导入（chat_core）", chat_core.MAX_TOOL_ROUNDS == 2)
try:
    from app.routers import promote as promote_router  # noqa: E402

    check(
        "业务调用点仍可正常导入（promote）且不再本地维护重复提示",
        not hasattr(promote_router, "STEP_SYSTEM_PROMPTS"),
    )
    from app.routers import reviews as reviews_router  # noqa: E402

    check("业务调用点仍可正常导入（reviews）", callable(reviews_router._llm_analysis))
except Exception as exc:  # pragma: no cover
    check("业务调用点仍可正常导入（promote / reviews）", False, repr(exc))

# ---------- 10. Harness 在 prompt 模块可用后仍端到端运行 ----------
from app.harness import run_orchestration  # noqa: E402

res = run_orchestration(
    {"productId": "p001", "budget": 5000, "goal": "conversion"},
    {
        "product": {
            "id": "p001",
            "name": "无线耳机",
            "category": "数码配件",
            "price": 199,
        },
        "catalog": [],
    },
)
check("图仍可端到端完成", res["status"] == "completed")
check("离线时未调用大模型", res["llmUsed"] is False)

# ---------- 11. skill 模块：四个能力技能 ----------
from app.skills import (  # noqa: E402
    get_skill,
    list_skill_meta,
    list_skills,
    run_skill,
    skill_names_for_agents,
    skill_stats,
)

print("=" * 62)
print("skills 模块：四个能力技能 + Harness 集成")
print("=" * 62)

skill_names = list_skills()
check(
    "技能注册表可列出 4 个能力技能",
    skill_names
    == [
        "audience_analysis",
        "bid_optimization",
        "creative_generation",
        "product_selection",
    ],
    str(skill_names),
)
check(
    "技能统计口径一致（注册表内 4 个）",
    skill_stats()["skills"] == 4,
    str(skill_stats()),
)

meta_list = list_skill_meta()
check(
    "技能元数据四项齐全（name/role/prompt/tools）",
    len(meta_list) == 4
    and all(
        m.get("name") and m.get("role") and m.get("prompt") and m.get("tools")
        for m in meta_list
    ),
    str(meta_list)[:200],
)
check(
    "每个技能的归属提示词都已登记在注册表",
    all(m["prompt"] in names for m in meta_list),
    str([m["prompt"] for m in meta_list]),
)

SKILL_PRODUCT = {
    "id": "p001",
    "name": "快手精选 无线蓝牙耳机 Pro",
    "category": "数码配件",
    "price": 199,
    "rating": 4.8,
}
SKILL_CATALOG = [
    {
        "id": "p001",
        "name": "无线蓝牙耳机 Pro",
        "category": "数码配件",
        "price": 199,
        "rating": 4.8,
    },
    {
        "id": "p002",
        "name": "智能手表 Ultra 运动版",
        "category": "智能穿戴",
        "price": 899,
        "rating": 4.6,
    },
    {
        "id": "p003",
        "name": "复古机械键盘 87 键",
        "category": "电脑外设",
        "price": 329,
        "rating": 4.9,
    },
]
SKILL_CONTEXT = {"product": SKILL_PRODUCT, "catalog": SKILL_CATALOG}
SKILL_PAYLOAD = {
    "product": SKILL_PRODUCT,
    "budget": 5000,
    "goal": "conversion",
    "request": {"budget": 5000, "goal": "conversion"},
}

# 每个技能都能独立调用，且返回统一结构
standalone: dict = {}
for _name in skill_names:
    try:
        _out = run_skill(_name, SKILL_PAYLOAD, SKILL_CONTEXT)
        standalone[_name] = _out
        check(
            f"技能可独立调用并返回结构化结果：{_name}",
            isinstance(_out, dict)
            and isinstance(_out.get("data"), dict)
            and bool(_out.get("data"))
            and bool(_out.get("summary"))
            and _out.get("source") == "skill"
            and _out.get("skill") == _name
            and isinstance(_out.get("tools"), list)
            and len(_out["tools"]) >= 1,
            str(_out)[:180],
        )
    except Exception as exc:  # pragma: no cover
        check(f"技能可独立调用并返回结构化结果：{_name}", False, repr(exc))

check(
    "技能声明的工具全部在工具 schema 中登记",
    not ({t for out in standalone.values() for t in out["tools"]} - set(tool_names())),
    str({t for out in standalone.values() for t in out["tools"]} - set(tool_names())),
)
check(
    "各技能返回结构字段名一致（data/summary/source/skill/tools）",
    all(
        set(out) == {"data", "summary", "source", "skill", "tools"}
        for out in standalone.values()
    ),
    str([sorted(out) for out in standalone.values()]),
)
check(
    "受众分析含人群结构与基准",
    "segments" in standalone["audience_analysis"]["data"]
    and "benchmark" in standalone["audience_analysis"]["data"],
)
check(
    "创意生成产出多组创意与预估点击率",
    len(standalone["creative_generation"]["data"].get("creatives") or []) >= 3,
    str(standalone["creative_generation"]["data"].keys()),
)
check(
    "选品技能产出排序与 ROI 预估",
    bool(standalone["product_selection"]["data"].get("ranking"))
    and "roi" in (standalone["product_selection"]["data"].get("roiEstimate") or {}),
)
check(
    "出价技能产出 oCPM 策略与预算分阶段",
    (standalone["bid_optimization"]["data"].get("strategy") or {}).get("bidType")
    == "oCPM"
    and len(
        (standalone["bid_optimization"]["data"].get("strategy") or {}).get("allocation")
        or []
    )
    == 3,
)

# 技能名 <-> Agent key 一一对应
mapping = skill_names_for_agents()
check(
    "技能与四个 Agent 一一对应",
    mapping
    == {
        "audience_analysis": "interest",
        "creative_generation": "creative",
        "product_selection": "selection",
        "bid_optimization": "bidding",
    },
    str(mapping),
)

# 未知技能抛 KeyError（由调用方降级）
try:
    run_skill("no_such_skill", SKILL_PAYLOAD, SKILL_CONTEXT)
    check("未知技能抛 KeyError", False, "未抛异常")
except KeyError:
    check("未知技能抛 KeyError", True)
except Exception as exc:  # pragma: no cover
    check("未知技能抛 KeyError", False, repr(exc))

check(
    "get_skill 可取到实例", get_skill("audience_analysis").name == "audience_analysis"
)

# ---------- 12. 技能与 Harness 能力探测层 / 图执行集成 ----------
from app.harness.capabilities import (  # noqa: E402
    call_skill,
    has_skill,
)

reset_probes()
report = capability_report()
check("capability_report() 中 skills 为 True", report["skills"] is True, str(report))
check("has_skill 命中已注册技能", has_skill("bid_optimization") is True)
check("has_skill 对未注册技能为 False", has_skill("no_such_skill") is False)

piped_skill = call_skill("audience_analysis", SKILL_PAYLOAD, SKILL_CONTEXT)
check(
    "capabilities.call_skill 返回技能结果 dict",
    isinstance(piped_skill, dict)
    and "segments" in (piped_skill.get("data") or {})
    and piped_skill.get("skill") == "audience_analysis",
    str(piped_skill)[:180],
)

res_skill = run_orchestration(
    {"productId": "p001", "budget": 5000, "goal": "conversion"},
    SKILL_CONTEXT,
)
check(
    "技能接入后图仍端到端完成且四 Agent 全部产出",
    res_skill["status"] == "completed"
    and res_skill["completed"] == ["interest", "creative", "selection", "bidding"],
    str(res_skill["completed"]),
)
check(
    "图内每个 Agent 产出都来自技能（source=skill 且带技能名）",
    all(
        a.get("source") == "skill" and a.get("skill") in skill_names
        for a in res_skill["agents"]
    ),
    str(
        [(a.get("agent"), a.get("source"), a.get("skill")) for a in res_skill["agents"]]
    ),
)
check(
    "图内每个 Agent 产出都携带工具清单",
    all(
        isinstance(a.get("tools"), list) and len(a["tools"]) >= 1
        for a in res_skill["agents"]
    ),
    str([(a.get("agent"), a.get("tools")) for a in res_skill["agents"]]),
)
check(
    "图内 Agent 产出结构与技能产出结构一致",
    all(
        {"data", "summary", "source", "skill", "tools"} <= set(a)
        for a in res_skill["agents"]
    ),
)

_graph_aud = next(a for a in res_skill["agents"] if a.get("agent") == "interest")
check(
    "受众分析：技能独立调用与图内执行结果一致（heatScore / 主人群）",
    standalone["audience_analysis"]["data"].get("heatScore")
    == (_graph_aud.get("data") or {}).get("heatScore")
    and standalone["audience_analysis"]["data"].get("segments")
    == (_graph_aud.get("data") or {}).get("segments"),
)

_graph_bid = next(a for a in res_skill["agents"] if a.get("agent") == "bidding")
check(
    "出价技能：独立调用与图内执行的关键数值一致（bidCpm / 日预算）",
    standalone["bid_optimization"]["data"]["strategy"]["bidCpm"]
    == (_graph_bid.get("data") or {})["strategy"]["bidCpm"]
    and standalone["bid_optimization"]["data"]["strategy"]["dailyBudget"]
    == (_graph_bid.get("data") or {})["strategy"]["dailyBudget"],
)

# ---------- 13. mcp 模块：协议 / 内置服务器 / 工具通道 ----------
import os as _os  # noqa: E402

import app.mcp as mcp  # noqa: E402
from app.harness import graph_topology  # noqa: E402
from app.harness.capabilities import call_tool as cap_call_tool  # noqa: E402
from app.harness.toolbox import tool_names as local_tool_names  # noqa: E402
from app.mcp import SERVERS, runtime as mcp_runtime  # noqa: E402
from app.mcp.protocol import (  # noqa: E402
    METHOD_INITIALIZE,
    METHOD_NOT_FOUND,
    METHOD_TOOLS_LIST,
    request as mcp_request,
    unwrap as mcp_unwrap,
)

print("=" * 62)
print("mcp 模块：协议 / 内置服务器 / 工具通道")
print("=" * 62)

reset_probes()
report_mcp = capability_report()
check("capability_report() 中 mcp 为 True", report_mcp["mcp"] is True, str(report_mcp))
check(
    "MCP 协议版本为 2024-11-05",
    mcp.protocol_version() == "2024-11-05",
    mcp.protocol_version(),
)

server_view = mcp.list_servers()
check(
    "内置服务器注册且在线（1 个 in-process）",
    len(server_view) == 1
    and server_view[0]["name"] == "ecommerce-platform"
    and server_view[0]["transport"] == "in-process"
    and server_view[0]["available"] is True,
    str(server_view),
)

mcp_stats = mcp.stats()
check("MCP 统计口径正确（7 个工具）", mcp_stats["toolCount"] == 7, str(mcp_stats))
check(
    "MCP 工具集与内置 toolbox 完全一致",
    mcp_stats["toolNames"] == sorted(local_tool_names()),
    str([mcp_stats["toolNames"], sorted(local_tool_names())]),
)

mcp_meta = mcp.list_tool_meta()
check(
    "MCP 工具元数据齐备（name/description/parameters/server）",
    len(mcp_meta) == 7
    and all(
        m.get("name")
        and m.get("description")
        and isinstance(m.get("parameters"), dict)
        and m.get("server") == "ecommerce-platform"
        for m in mcp_meta
    ),
    str(mcp_meta)[:220],
)

mcp_defs = mcp.tool_definitions()
check(
    "MCP 工具可转为 function-calling 定义（7 个）",
    len(mcp_defs) == 7
    and all(
        d.get("type") == "function" and d["function"].get("name") for d in mcp_defs
    ),
    str([d.get("type") for d in mcp_defs]),
)

bench_call = mcp.call_tool("category_benchmark", {"category": "数码配件"})
check(
    "MCP 通道调用内置工具返回业务数据",
    bench_call.get("matched") is True and bench_call.get("cpm") == 12.5,
    str(bench_call)[:180],
)
_injected = mcp.call_tool("get_products", {"limit": 2}, {"catalog": SKILL_CATALOG})
check(
    "MCP 通道可注入上下文（get_products 读到候选池并受 limit 约束）",
    _injected.get("total") == len(SKILL_CATALOG)
    and len(_injected.get("items") or []) == 2,
    str(_injected)[:180],
)
check(
    "MCP 通道未注入上下文时读不到候选池（证明上下文生效）",
    not (mcp.call_tool("get_products", {"limit": 2}, {}).get("items") or []),
    str(mcp.call_tool("get_products", {"limit": 2}, {})),
)
check(
    "调用未注册工具返回 _mcp_missing 标记（不抛异常）",
    mcp.call_tool("no_such_tool", {}, {}).get("_mcp_missing") is True,
    str(mcp.call_tool("no_such_tool", {}, {})),
)

channels = {
    cap_call_tool(name, {}, {}).get("_channel") for name in mcp_stats["toolNames"]
}
check(
    "Harness 工具调用默认经 MCP 通道（7 个工具 _channel 均为 mcp）",
    channels == {"mcp"},
    str(channels),
)
check(
    "未注册工具回退内置实现（_channel=local）",
    cap_call_tool("no_such_tool", {}, {}).get("_channel") == "local",
    str(cap_call_tool("no_such_tool", {}, {})),
)

topo_tools = graph_topology()["tools"]
check(
    "图拓扑中的工具来源为 MCP（与 MCP 工具集一致）",
    sorted(t["name"] for t in topo_tools) == mcp_stats["toolNames"],
    str([t["name"] for t in topo_tools]),
)

platform_server = SERVERS.get("ecommerce-platform")
init_result = mcp_unwrap(
    platform_server.handle(
        mcp_request(METHOD_INITIALIZE, {"protocolVersion": "2024-11-05"}, msg_id=1)
    )
)
check(
    "MCP initialize 返回协议版本与服务器信息",
    init_result.get("protocolVersion") == "2024-11-05"
    and (init_result.get("serverInfo") or {}).get("name") == "ecommerce-platform",
    str(init_result)[:180],
)

tools_result = mcp_unwrap(
    platform_server.handle(mcp_request(METHOD_TOOLS_LIST, {}, msg_id=2))
)
check(
    "MCP tools/list 返回 7 个工具",
    len(tools_result.get("tools") or []) == 7,
    str(len(tools_result.get("tools") or [])),
)

bad_tool = platform_server.handle(
    mcp_request("tools/call", {"name": "no_such_tool", "arguments": {}}, msg_id=3)
)
check(
    "调用未注册工具返回 -32601",
    (bad_tool.get("error") or {}).get("code") == METHOD_NOT_FOUND,
    str(bad_tool)[:180],
)

bad_method = platform_server.handle(mcp_request("no/such/method", {}, msg_id=4))
check(
    "未知方法返回 -32601",
    (bad_method.get("error") or {}).get("code") == METHOD_NOT_FOUND,
    str(bad_method)[:180],
)

# ---------- 14. 外部服务器声明与 LangGraph 工具节点桥接 ----------
print("=" * 62)
print("mcp 模块：外部服务器声明 + LangGraph 工具节点")
print("=" * 62)

_prev_env = _os.environ.get(mcp.EXTERNAL_SERVERS_ENV)
_os.environ[mcp.EXTERNAL_SERVERS_ENV] = (
    '[{"name": "fs", "transport": "stdio", "command": "npx",'
    ' "args": ["-y", "@modelcontextprotocol/server-filesystem", "/tmp"]}]'
)
try:
    external = mcp.external_specs()
    check(
        "外部服务器声明可解析（MCP_SERVERS 环境变量）",
        len(external) == 1
        and external[0].name == "fs"
        and external[0].command == "npx"
        and external[0].transport == "stdio"
        and list(external[0].to_dict()["args"])
        == ["-y", "@modelcontextprotocol/server-filesystem", "/tmp"],
        str(external),
    )
    view_with_external = mcp.list_servers()
    ext_view = [s for s in view_with_external if s["name"] == "fs"]
    check(
        "外部 stdio 服务器在缺 mcp SDK 时标记不可用且给出原因",
        len(ext_view) == 1
        and ext_view[0]["available"] is False
        and bool(ext_view[0]["reason"]),
        str(ext_view),
    )
    check(
        "外部服务器声明不影响内置服务器可用性",
        any(
            s["name"] == "ecommerce-platform" and s["available"]
            for s in view_with_external
        ),
    )
finally:
    if _prev_env is None:
        _os.environ.pop(mcp.EXTERNAL_SERVERS_ENV, None)
    else:
        _os.environ[mcp.EXTERNAL_SERVERS_ENV] = _prev_env

check(
    "外部服务器声明清理后恢复为仅内置服务器",
    [s["name"] for s in mcp.list_servers()] == ["ecommerce-platform"],
    str([s["name"] for s in mcp.list_servers()]),
)

check(
    "langchain/langgraph 桥接可用（StructuredTool + ToolNode）",
    mcp.langchain_ready() is True,
)
check("桥接无错误信息", mcp.bridge_error() == "", mcp.bridge_error())

lc_tools = mcp.build_langchain_tools()
check(
    "MCP 工具桥接为 LangChain 工具对象（7 个）",
    len(lc_tools) == 7 and all(getattr(t, "name", "") for t in lc_tools),
    str([getattr(t, "name", "") for t in lc_tools]),
)

tool_node = mcp.build_tool_node()
check(
    "可构建 LangGraph ToolNode",
    tool_node is not None and type(tool_node).__name__ == "ToolNode",
    type(tool_node).__name__,
)

node_view = mcp.tool_node_view()
check(
    "工具节点视图可用且工具数正确",
    node_view.get("available") is True and node_view.get("toolCount") == 7,
    str(node_view),
)

from langchain_core.messages import AIMessage  # noqa: E402

subgraph = mcp.build_tool_subgraph()
check("可构建工具子图（mcp_tools 节点）", subgraph is not None)

_tool_calls = [
    {"id": "call-1", "name": "get_products", "args": {"limit": 1}},
    {"id": "call-2", "name": "category_benchmark", "args": {"category": "数码配件"}},
]
with mcp_runtime.context_scope({"catalog": SKILL_CATALOG}):
    sub_state = subgraph.invoke(
        {"messages": [AIMessage(content="", tool_calls=_tool_calls)]}
    )
sub_tool_msgs = [m for m in sub_state["messages"] if getattr(m, "type", "") == "tool"]
check(
    "工具子图执行回填 2 条 ToolMessage（携带 tool_call_id）",
    len(sub_tool_msgs) == 2
    and {m.tool_call_id for m in sub_tool_msgs} == {"call-1", "call-2"},
    str([(m.tool_call_id, m.name) for m in sub_tool_msgs]),
)
_by_id = {m.tool_call_id: m for m in sub_tool_msgs}
import json as _json  # noqa: E402

_call1 = _json.loads(_by_id["call-1"].content)
_call2 = _json.loads(_by_id["call-2"].content)
check(
    "子图内工具可注入上下文并正确路由到对应工具",
    len(_call1.get("items") or []) == 1
    and _call1.get("total") == len(SKILL_CATALOG)
    and _call2.get("matched") is True
    and _call2.get("cpm") == 12.5,
    str([_call1, _call2])[:220],
)

fallback_calls = mcp.run_tool_calls(_tool_calls, context={"catalog": SKILL_CATALOG})
check(
    "兜底执行器 run_tool_calls 可用（不依赖 langgraph）",
    len(fallback_calls) == 2
    and all(c.get("ok") is True and c.get("id") for c in fallback_calls),
    str(fallback_calls)[:220],
)

mcp_topo = graph_topology()["mcp"]
check(
    "图拓扑含 MCP 段（协议版本 / 服务器 / 工具节点）",
    mcp_topo.get("available") is True
    and mcp_topo.get("protocolVersion") == "2024-11-05"
    and len(mcp_topo.get("tools") or []) == 7
    and (mcp_topo.get("toolNode") or {}).get("available") is True,
    str(mcp_topo)[:220],
)

res_mcp = run_orchestration(
    {"productId": "p001", "budget": 5000, "goal": "conversion"},
    SKILL_CONTEXT,
)
check(
    "MCP 接入后图仍端到端完成且四 Agent 全部产出",
    res_mcp["status"] == "completed"
    and res_mcp["completed"] == ["interest", "creative", "selection", "bidding"],
    str(res_mcp["completed"]),
)
check(
    "三个可选模块同时可用（prompts/skills/mcp）",
    all(capability_report().values()),
    str(capability_report()),
)

print(f"\n结果: {PASS} 通过, {FAIL} 失败")
sys.exit(1 if FAIL else 0)
