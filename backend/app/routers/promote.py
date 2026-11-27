"""一键推广接口。

创建任务时不再返回"待执行 + 前端演示动画"的占位任务，而是**基于商品真实数据**
同步跑完 5 个步骤：
1) 商品分析（真实标签 / 评分 / 销量 / 评价量）；
2) 受众定位（Harness 工具 build_audience 人群建模）；
3) 创意生成（Harness 工具 generate_creatives）；
4) 出价策略（category_benchmark + rank_products + plan_bidding）；
5) 投放启动（按出价策略的预估曝光 / 点击 / 转化落位）。
每步结论由真实数据算出，并记录真实耗时；同时产出一份 CampaignPlan 形状的投放计划。
提示词集中管理在 app/prompts/ 提示词注册表（版本化），配置了大模型 Key 时
用 GLM 为每步追加一段补充结论。
"""

import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.harness.capabilities import call_tool, public_view
from app.models import Product, PromoteTask
from app.prompts import render_system, render_user
from app.schemas import PromoteRequest
from app.serializers import promote_task_public, product_public
from app.services.llm import chat_glm

router = APIRouter(prefix="/api/promote", tags=["promote"])

STEP_TEMPLATE = [
    {
        "id": 1,
        "name": "商品分析",
        "description": "AI 分析商品特征、卖点与目标人群",
        "status": "pending",
    },
    {
        "id": 2,
        "name": "受众定位",
        "description": "推理最佳目标受众画像",
        "status": "pending",
    },
    {
        "id": 3,
        "name": "创意生成",
        "description": "自动生成广告标题与素材",
        "status": "pending",
    },
    {
        "id": 4,
        "name": "出价策略",
        "description": "制定最优出价与预算分配",
        "status": "pending",
    },
    {
        "id": 5,
        "name": "投放启动",
        "description": "一键启动广告投放",
        "status": "pending",
    },
]

# 步骤角色提示统一登记在 app/prompts/ 的注册表里（promote.step.{id}），
# 这里只按步骤号从注册表取用，不再本地维护重复文案。
DEFAULT_GOAL = "conversion"
CAMPAIGN_DAYS = 7


def _llm_step_result(
    step_id: int, step_name: str, description: str, product_name: str
) -> str:
    """调用 GLM 生成某一步骤的补充结论；未配置 Key 或失败时返回空字符串。"""
    text = chat_glm(
        [
            {
                "role": "system",
                "content": render_system(
                    f"promote.step.{step_id}", default="你是电商投放助手。"
                ),
            },
            {
                "role": "user",
                "content": render_user(
                    "promote.step.user",
                    default="推广商品：{product}。请给出结论。",
                    product=product_name,
                    step=step_name,
                    description=description,
                ),
            },
        ],
        temperature=0.5,
        max_tokens=100,
    )
    # chat_glm 返回 dict：{"content", "tool_calls", ...}；失败返回 None
    if not text:
        return ""
    return text.get("content") or ""


# ---------- Harness 工具调用 ----------


def _tool(
    name: str, payload: Dict[str, Any], context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """调用 Harness 工具（MCP 通道优先，回退内置实现），并剥离内部标记字段。"""
    result = public_view(call_tool(name, payload, context or {}))
    return result if isinstance(result, dict) else {}


def _parse_age_range(age: Any) -> List[int]:
    """把人群段的年龄字符串（如 "22-30"）解析成 [lo, hi]；解析失败回落 [18, 35]。"""
    try:
        low, high = str(age).replace("岁", "").split("-")
        lo, hi = int(low), int(high)
        if 0 < lo <= hi:
            return [lo, hi]
    except Exception:
        pass
    return [18, 35]


def _conclusion_text(
    step_id: int, product: Product, step_name: str, description: str, data_text: str
) -> str:
    """步骤结论 = 真实数据结论（+ 可选大模型补充）。"""
    llm_text = _llm_step_result(step_id, step_name, description, product.name or "")
    if llm_text:
        return f"{data_text}｜AI 补充：{llm_text}"
    return data_text


# ---------- 任务与投放计划构建 ----------


def _build_task_payload(
    product: Product, catalog: List[Dict[str, Any]], budget: float, goal: str
) -> Dict[str, Any]:
    """按真实数据跑完 5 步，返回 {steps, plan}。"""
    payload = product_public(product)
    tags = list(product.tags or [])
    rating = float(product.rating or 0)
    price = float(product.price or 0)
    original = float(product.original_price or 0)
    sales = int(product.sales_count or 0)
    reviews = int(product.review_count or 0)

    steps: List[Dict[str, Any]] = []
    plan: Dict[str, Any] = {}

    # --- 步骤 1：商品分析（真实商品字段） ---
    begin = time.perf_counter()
    discount = (
        f"，折扣 {round(price / original * 10, 1)} 折" if original > price > 0 else ""
    )
    data_text = (
        f"识别到 {len(tags)} 个核心卖点：{'、'.join(tags[:3]) or '高性价比'}；"
        f"评分 {rating:.1f} 分，累计销量 {sales:,} 件，评价 {reviews:,} 条，"
        f"类目「{product.category}」，到手价 ¥{price:g}{discount}"
    )
    step1_result = _conclusion_text(
        1, product, "商品分析", "AI 分析商品特征、卖点与目标人群", data_text
    )
    step1_duration = round((time.perf_counter() - begin) * 1000, 2)

    # --- 步骤 2：受众定位（Harness 人群建模） ---
    begin = time.perf_counter()
    audience = _tool("build_audience", {"product": payload})
    segments = audience.get("segments") or []
    data_text = (
        f"{audience.get('summary') or '完成受众建模'}"
        f"（共 {len(segments)} 类人群，意图分 {audience.get('intentScore', 0)}）"
    )
    step2_result = _conclusion_text(
        2, product, "受众定位", "推理最佳目标受众画像", data_text
    )
    step2_duration = round((time.perf_counter() - begin) * 1000, 2)

    # --- 步骤 3：创意生成（Harness 创意生成） ---
    begin = time.perf_counter()
    creatives = _tool(
        "generate_creatives", {"product": payload, "audience": audience, "count": 3}
    )
    creative_list = creatives.get("creatives") or []
    primary = creatives.get("primary") or {}
    data_text = (
        f"{creatives.get('summary') or '完成创意生成'}"
        f"；主推素材「{primary.get('title', '-')}」"
    )
    step3_result = _conclusion_text(
        3, product, "创意生成", "自动生成广告标题与素材", data_text
    )
    step3_duration = round((time.perf_counter() - begin) * 1000, 2)

    # --- 步骤 4：出价策略（类目基准 + 选品打分 + 出价编排） ---
    begin = time.perf_counter()
    benchmark = _tool("category_benchmark", {"category": product.category})
    selection = _tool("rank_products", {"catalog": catalog, "goal": goal, "limit": 3})
    bidding = _tool(
        "plan_bidding",
        {
            "budget": budget,
            "benchmark": benchmark,
            "selection": selection,
            "audience": audience,
        },
    )
    strategy = bidding.get("strategy") or {}
    expected = strategy.get("expected") or {}
    data_text = (
        f"{bidding.get('summary') or '完成出价编排'}"
        f"；类目基准 CPM ¥{benchmark.get('cpm', 0)}"
        f"（{'命中类目' if benchmark.get('matched') else '通用基准'}），"
        f"竞争度 {benchmark.get('competition', 0)}"
    )
    step4_result = _conclusion_text(
        4, product, "出价策略", "制定最优出价与预算分配", data_text
    )
    step4_duration = round((time.perf_counter() - begin) * 1000, 2)

    # --- 步骤 5：投放启动（按出价策略的预估结果落位） ---
    begin = time.perf_counter()
    daily = strategy.get("dailyBudget") or round(budget / CAMPAIGN_DAYS, 2)
    data_text = (
        f"已按每日 ¥{daily}、共 {CAMPAIGN_DAYS} 天启动 oCPM 投放"
        f"（预算合计 ¥{budget:g}），预计曝光 {int(expected.get('impressions') or 0):,} 次、"
        f"点击 {int(expected.get('clicks') or 0):,} 次、"
        f"转化 {int(expected.get('conversions') or 0):,} 单，"
        f"预估 ROI {expected.get('roi', 0)}"
    )
    step5_result = _conclusion_text(
        5, product, "投放启动", "一键启动广告投放", data_text
    )
    step5_duration = round((time.perf_counter() - begin) * 1000, 2)

    durations = [
        step1_duration,
        step2_duration,
        step3_duration,
        step4_duration,
        step5_duration,
    ]
    results = [step1_result, step2_result, step3_result, step4_result, step5_result]
    for index, template in enumerate(STEP_TEMPLATE):
        steps.append(
            {
                "id": template["id"],
                "name": template["name"],
                "description": template["description"],
                "status": "completed",
                "result": results[index],
                "duration": durations[index],
            }
        )

    # --- 投放计划（CampaignPlan 形状，不写入 campaigns 表） ---
    impressions = int(expected.get("impressions") or 0)
    clicks = int(expected.get("clicks") or 0)
    conversions = int(expected.get("conversions") or 0)
    revenue = float(expected.get("revenue") or 0)
    primary_segment = segments[0] if segments else {}
    ranking = selection.get("ranking") or []
    top_pick = ranking[0] if ranking else {}

    start = date.today()
    plan = {
        "id": f"cp-{int(time.time() * 1000)}",
        "name": f"{product.name} 智能投放计划",
        "status": "running",
        "budget": round(budget, 2),
        "spent": 0,
        "startDate": start.isoformat(),
        "endDate": (start + timedelta(days=CAMPAIGN_DAYS)).isoformat(),
        "targetAudience": {
            "ageRange": _parse_age_range(primary_segment.get("age")),
            "gender": "all",
            "regions": ["全国"],
            "interests": list(audience.get("topInterests") or [])[:8],
            "estimatedReach": impressions,
        },
        "products": [payload],
        "metrics": {
            "impressions": impressions,
            "clicks": clicks,
            "ctr": round(clicks / impressions * 100, 2) if impressions else 0,
            "conversions": conversions,
            "cvr": round(conversions / clicks * 100, 2) if clicks else 0,
            "roi": expected.get("roi", 0),
            "gmv": round(revenue, 2),
        },
        "agentResults": [
            {
                "agentType": "interest",
                "status": "completed",
                "output": {
                    "segments": len(segments),
                    "topInterests": list(audience.get("topInterests") or [])[:3],
                    "intentScore": audience.get("intentScore", 0),
                },
                "confidence": round(
                    min(0.99, float(audience.get("intentScore") or 0) / 100), 2
                ),
                "executionTime": step2_duration,
            },
            {
                "agentType": "creative",
                "status": "completed",
                "output": {
                    "creatives": len(creative_list),
                    "primaryAngle": primary.get("angle", ""),
                    "expectedCtr": primary.get("expectedCtr", 0),
                },
                "confidence": round(
                    min(0.99, float(primary.get("expectedCtr") or 0) * 20), 2
                ),
                "executionTime": step3_duration,
            },
            {
                "agentType": "product",
                "status": "completed",
                "output": {
                    "selected": selection.get("recommended") or [],
                    "top": top_pick.get("name", ""),
                    "topScore": top_pick.get("score", 0),
                },
                "confidence": round(min(0.99, float(top_pick.get("score") or 0)), 2),
                "executionTime": step4_duration,
            },
            {
                "agentType": "bidding",
                "status": "completed",
                "output": {
                    "bidType": strategy.get("bidType", ""),
                    "bidCpm": strategy.get("bidCpm", 0),
                    "dailyBudget": daily,
                    "expectedRoi": expected.get("roi", 0),
                },
                "confidence": round(min(0.99, float(expected.get("roi") or 0) / 5), 2),
                "executionTime": step5_duration,
            },
        ],
    }
    return {"steps": steps, "plan": plan}


@router.post("")
def create_task(body: PromoteRequest, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == body.productId).first()
    if not product:
        return {"success": False, "error": "商品不存在"}

    catalog = [product_public(p) for p in db.query(Product).all()]
    built = _build_task_payload(product, catalog, float(body.budget), DEFAULT_GOAL)

    task = PromoteTask(
        id=f"pt-{int(time.time() * 1000)}",
        status="completed",
        current_step=len(built["steps"]),
        total_steps=len(STEP_TEMPLATE),
        steps=built["steps"],
        result=built["plan"],
        created_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return {"success": True, "data": promote_task_public(task)}


@router.get("")
def get_tasks(taskId: str = Query(None), db: Session = Depends(get_db)):
    if taskId:
        task = db.query(PromoteTask).filter(PromoteTask.id == taskId).first()
        if not task:
            return {"success": False, "error": "任务不存在"}
        return {"success": True, "data": promote_task_public(task)}

    tasks = db.query(PromoteTask).all()
    return {"success": True, "data": [promote_task_public(t) for t in tasks]}
