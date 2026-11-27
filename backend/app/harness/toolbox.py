"""Harness 内置工具集（toolbox）。

定位：**无外部依赖的领域工具层**。两类能力：
1. 数据访问类：拿商品池、类目基准数据（行业 CPM/CTR/CVR、竞争度）；
2. 计算类：受众建模、创意生成、选品打分、出价编排、ROI 估算。

设计约定：
- 纯函数，不依赖数据库会话与网络 —— 数据由调用方（API 层）通过 context 注入，
  保证图在离线环境、无大模型 Key 时也能端到端跑通；
- 每个工具带 `TOOL_SPECS` 元数据（描述 + 参数 schema），可被 MCP 模块直接注册为 MCP 工具；
- `execute_tool()` 是统一调用入口：优先走 MCP 通道（若已启用），否则用内置实现。
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

# ---------- 类目基准数据（模拟平台行业大盘，实际项目可替换为真实数据源） ----------

CATEGORY_BENCHMARK: Dict[str, Dict[str, Any]] = {
    "数码配件": {
        "cpm": 12.5,
        "ctr": 0.034,
        "cvr": 0.029,
        "competition": 1.15,
        "aov": 320,
    },
    "智能穿戴": {
        "cpm": 14.0,
        "ctr": 0.031,
        "cvr": 0.026,
        "competition": 1.22,
        "aov": 680,
    },
    "电脑外设": {
        "cpm": 11.0,
        "ctr": 0.036,
        "cvr": 0.031,
        "competition": 1.08,
        "aov": 420,
    },
    "厨房电器": {
        "cpm": 10.2,
        "ctr": 0.033,
        "cvr": 0.024,
        "competition": 1.05,
        "aov": 460,
    },
    "家用电器": {
        "cpm": 11.6,
        "ctr": 0.030,
        "cvr": 0.022,
        "competition": 1.10,
        "aov": 560,
    },
    "运动户外": {
        "cpm": 9.4,
        "ctr": 0.038,
        "cvr": 0.030,
        "competition": 0.96,
        "aov": 380,
    },
}
DEFAULT_BENCHMARK: Dict[str, Any] = {
    "cpm": 10.5,
    "ctr": 0.032,
    "cvr": 0.025,
    "competition": 1.0,
    "aov": 400,
}

# ---------- 受众库（按类目给出典型人群结构，缺失时使用通用人群） ----------

SEGMENT_LIBRARY: Dict[str, List[Dict[str, Any]]] = {
    "数码配件": [
        {
            "name": "通勤数码党",
            "share": 0.36,
            "age": "22-30",
            "interests": ["通勤", "降噪", "性价比", "长续航"],
        },
        {
            "name": "音频发烧友",
            "share": 0.28,
            "age": "20-35",
            "interests": ["音质", "Hi-Res", "单元架构"],
        },
        {
            "name": "职场办公族",
            "share": 0.22,
            "age": "26-40",
            "interests": ["会议通话", "多设备切换"],
        },
        {
            "name": "礼品尝鲜人群",
            "share": 0.14,
            "age": "18-45",
            "interests": ["送礼", "新品", "颜值"],
        },
    ],
    "智能穿戴": [
        {
            "name": "运动健身人群",
            "share": 0.38,
            "age": "20-35",
            "interests": ["跑步", "心率", "运动记录"],
        },
        {
            "name": "健康管理用户",
            "share": 0.26,
            "age": "28-45",
            "interests": ["睡眠监测", "健康数据"],
        },
        {
            "name": "数码尝鲜族",
            "share": 0.22,
            "age": "18-28",
            "interests": ["新功能", "智能联动"],
        },
        {
            "name": "商务通勤人群",
            "share": 0.14,
            "age": "25-40",
            "interests": ["效率", "消息提醒"],
        },
    ],
    "电脑外设": [
        {
            "name": "电竞玩家",
            "share": 0.34,
            "age": "18-30",
            "interests": ["手感", "轴体", "RGB"],
        },
        {
            "name": "程序员办公族",
            "share": 0.32,
            "age": "24-38",
            "interests": ["静音", "效率", "耐用"],
        },
        {
            "name": "远程办公人群",
            "share": 0.20,
            "age": "26-42",
            "interests": ["人体工学", "多设备"],
        },
        {
            "name": "学生党",
            "share": 0.14,
            "age": "16-24",
            "interests": ["入门价位", "外观"],
        },
    ],
    "厨房电器": [
        {
            "name": "家庭主妇/主夫",
            "share": 0.40,
            "age": "28-45",
            "interests": ["省时", "易清洗", "健康"],
        },
        {
            "name": "租房青年",
            "share": 0.26,
            "age": "22-32",
            "interests": ["小体积", "多功能", "性价比"],
        },
        {
            "name": "宝妈人群",
            "share": 0.22,
            "age": "25-38",
            "interests": ["辅食", "安全材质"],
        },
        {
            "name": "健康饮食人群",
            "share": 0.12,
            "age": "24-40",
            "interests": ["低油", "轻食"],
        },
    ],
    "运动户外": [
        {
            "name": "跑步爱好者",
            "share": 0.36,
            "age": "20-38",
            "interests": ["缓震", "轻量", "透气"],
        },
        {
            "name": "健身塑形人群",
            "share": 0.28,
            "age": "22-35",
            "interests": ["支撑", "训练"],
        },
        {
            "name": "日常通勤健走族",
            "share": 0.24,
            "age": "25-45",
            "interests": ["舒适", "百搭"],
        },
        {
            "name": "户外徒步人群",
            "share": 0.12,
            "age": "24-40",
            "interests": ["抓地", "耐磨"],
        },
    ],
}
DEFAULT_SEGMENTS: List[Dict[str, Any]] = [
    {
        "name": "平台泛电商人群",
        "share": 0.42,
        "age": "20-35",
        "interests": ["性价比", "爆款", "口碑"],
    },
    {
        "name": "品质升级人群",
        "share": 0.30,
        "age": "28-45",
        "interests": ["品牌", "品质", "售后"],
    },
    {
        "name": "冲动尝鲜人群",
        "share": 0.28,
        "age": "18-30",
        "interests": ["新品", "直播", "限时优惠"],
    },
]

# ---------- 工具元数据（可被 MCP 模块注册为 MCP 工具） ----------

TOOL_SPECS: Dict[str, Dict[str, Any]] = {
    "get_products": {
        "description": "查询平台候选商品池，可按类目过滤并限制数量",
        "parameters": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "description": "商品类目，可选"},
                "limit": {
                    "type": "integer",
                    "description": "返回数量，默认 6，最大 20",
                },
            },
        },
    },
    "category_benchmark": {
        "description": "查询类目行业基准（CPM / CTR / CVR / 竞争度 / 客单价）",
        "parameters": {
            "type": "object",
            "properties": {"category": {"type": "string", "description": "商品类目"}},
            "required": ["category"],
        },
    },
    "build_audience": {
        "description": "基于商品特征建模目标受众：人群结构、兴趣标签、消费意图分",
        "parameters": {
            "type": "object",
            "properties": {"product": {"type": "object", "description": "商品快照"}},
            "required": ["product"],
        },
    },
    "generate_creatives": {
        "description": "基于受众画像生成广告创意（标题 / 文案 / 投放角度 / 预估点击率）",
        "parameters": {
            "type": "object",
            "properties": {
                "product": {"type": "object"},
                "audience": {"type": "object"},
                "count": {"type": "integer", "description": "生成条数，默认 3"},
            },
            "required": ["product"],
        },
    },
    "rank_products": {
        "description": "对候选商品池按价格竞争力 / 口碑 / 热度 / 类目匹配打分排序",
        "parameters": {
            "type": "object",
            "properties": {
                "catalog": {"type": "array", "description": "候选商品列表"},
                "goal": {"type": "string", "description": "投放目标"},
                "limit": {"type": "integer", "description": "返回数量，默认 3"},
            },
            "required": ["catalog"],
        },
    },
    "estimate_roi": {
        "description": "根据预算、CPM、CTR、CVR、客单价估算曝光/点击/转化/ROI",
        "parameters": {
            "type": "object",
            "properties": {
                "budget": {"type": "number"},
                "cpm": {"type": "number"},
                "ctr": {"type": "number"},
                "cvr": {"type": "number"},
                "aov": {"type": "number"},
            },
            "required": ["budget", "cpm"],
        },
    },
    "plan_bidding": {
        "description": "生成出价与预算分配策略：CPM/CPC、日预算、放量节奏、预期 ROI",
        "parameters": {
            "type": "object",
            "properties": {
                "budget": {"type": "number"},
                "benchmark": {"type": "object"},
                "selection": {"type": "object", "description": "选品 Agent 结果"},
            },
            "required": ["budget"],
        },
    },
}


def tool_names() -> List[str]:
    return sorted(TOOL_SPECS.keys())


# ---------- 数据访问类工具 ----------


def get_products(
    context: Optional[Dict[str, Any]] = None,
    category: Optional[str] = None,
    limit: int = 6,
) -> Dict[str, Any]:
    """从上下文注入的商品池中取商品；可按类目过滤。"""
    catalog: List[Dict[str, Any]] = list((context or {}).get("catalog") or [])
    items = [p for p in catalog if not category or p.get("category") == category]
    if not items:
        items = catalog
    size = max(1, min(int(limit or 6), 20))
    picked = items[:size]
    return {"category": category, "total": len(items), "items": picked}


def category_benchmark(category: Optional[str] = None) -> Dict[str, Any]:
    """类目行业基准；未命中时返回通用基准（并标注 matched=False）。"""
    key = (category or "").strip()
    data = CATEGORY_BENCHMARK.get(key)
    if data:
        return {"category": key, "matched": True, **data}
    fallback = dict(DEFAULT_BENCHMARK)
    # 未命中类目时给一个确定的微调，避免所有类目完全同值
    if key:
        offset = (sum(ord(c) for c in key) % 7) / 100.0
        fallback["cpm"] = round(fallback["cpm"] * (1 + offset), 2)
        fallback["competition"] = round(fallback["competition"] * (1 + offset / 2), 3)
    return {"category": key or "未知类目", "matched": False, **fallback}


# ---------- 计算类工具 ----------


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _price_factor(product: Dict[str, Any]) -> float:
    """价格竞争力：折扣越深、越高分（0~1）。"""
    price = float(product.get("price") or 0)
    original = float(product.get("originalPrice") or product.get("original_price") or 0)
    if price <= 0:
        return 0.5
    if original <= 0:
        return 0.6
    discount = _clamp(1 - price / original, 0.0, 0.6)
    return _clamp(0.5 + discount * 1.2, 0.0, 1.0)


def _heat_factor(product: Dict[str, Any]) -> float:
    """热度：由销量/评价数取对数归一。"""
    sales = float(product.get("salesCount") or product.get("sales_count") or 0)
    reviews = float(product.get("reviewCount") or product.get("review_count") or 0)
    score = 0.0
    if sales > 0:
        score += _clamp(math.log10(sales) / 5.0, 0.0, 1.0) * 0.6
    if reviews > 0:
        score += _clamp(math.log10(reviews) / 4.0, 0.0, 1.0) * 0.4
    return _clamp(score, 0.0, 1.0)


def build_audience(product: Dict[str, Any]) -> Dict[str, Any]:
    """受众建模：人群结构 + 兴趣标签 + 消费意图分。"""
    product = product or {}
    category = product.get("category") or ""
    segments = SEGMENT_LIBRARY.get(category) or DEFAULT_SEGMENTS
    segments = [dict(s) for s in segments]

    tags = list(product.get("tags") or [])
    # 商品标签加权进入高优人群的兴趣面
    if tags:
        for seg in segments[:2]:
            merged = list(dict.fromkeys(list(seg.get("interests", [])) + tags[:3]))
            seg["interests"] = merged[:6]

    rating = float(product.get("rating") or 0)
    intent = (
        55.0
        + rating * 6.0
        + _heat_factor(product) * 25.0
        + _price_factor(product) * 10.0
    )
    intent_score = round(_clamp(intent, 0, 100), 1)

    top_interests: List[str] = []
    for seg in segments:
        for tag in seg.get("interests", []):
            if tag not in top_interests:
                top_interests.append(tag)
    top_interests = top_interests[:8]

    primary = segments[0] if segments else {}
    summary = (
        f"锁定核心人群「{primary.get('name', '泛电商人群')}」"
        f"（占比 {int(round(primary.get('share', 0) * 100))}%），"
        f"消费意图分 {intent_score}，主攻兴趣：{'、'.join(top_interests[:3]) or '性价比'}"
    )
    return {
        "segments": segments,
        "topInterests": top_interests,
        "intentScore": intent_score,
        "heatScore": round(_heat_factor(product), 3),
        "priceScore": round(_price_factor(product), 3),
        "summary": summary,
    }


_CREATIVE_ANGLES = (
    ("人群共鸣", "把受众身份写进标题，制造“说的就是我”的代入感"),
    ("痛点直击", "指向具体使用痛点，用一句承诺换点击"),
    ("促销驱动", "价格锚点 + 限时感，压缩决策时间"),
    ("口碑背书", "用评分与评价量做信任状，降低试错顾虑"),
)


def generate_creatives(
    product: Dict[str, Any], audience: Optional[Dict[str, Any]] = None, count: int = 3
) -> Dict[str, Any]:
    """创意生成：标题 + 文案 + 投放角度 + 预估点击率。"""
    product = product or {}
    audience = audience or {}
    name = product.get("name") or "推广商品"
    price = product.get("price")
    original = product.get("originalPrice") or product.get("original_price")
    rating = product.get("rating")
    sales = product.get("salesCount") or product.get("sales_count")
    segments = audience.get("segments") or DEFAULT_SEGMENTS
    interests: List[str] = list(audience.get("topInterests") or []) or list(
        product.get("tags") or []
    )
    base_ctr = float(audience.get("baseCtr") or 0.032)

    creatives: List[Dict[str, Any]] = []
    size = max(1, min(int(count or 3), 4))
    for i in range(size):
        angle_name, angle_desc = _CREATIVE_ANGLES[i % len(_CREATIVE_ANGLES)]
        seg = segments[i % len(segments)]
        interest = interests[i % len(interests)] if interests else "爆款"
        if angle_name == "人群共鸣":
            title = f"{seg.get('name', '大家都在买')}都在抢的{name}"
            copy = f"专为{seg.get('age', '20-35')}岁人群挑选，主打{interest}，{name}一次满足日常高频场景。"
        elif angle_name == "痛点直击":
            title = f"{interest}不够用？{name}一次解决"
            copy = f"针对{interest}这一高频痛点重新设计，{name}把体验短板直接补上，用过的都说顺手。"
        elif angle_name == "促销驱动":
            if price and original and float(original) > 0:
                off = round(float(price) / float(original) * 10, 1)
                title = f"限时{off}折！{name}到手价 ¥{price}"
            else:
                title = f"限时直降！{name}今日特惠"
            copy = f"{name}今日优惠开启，价格直接下探，错过再等一年，手慢无。"
        else:
            title = f"{round(float(rating or 4.8), 1)}分好评 · {name}"
            copy = f"已有 {int(float(sales or 0)):,} 人入手，{name}口碑稳定，选它省心不踩坑。"

        creatives.append(
            {
                "id": f"cr-{i + 1}",
                "title": title,
                "copy": copy,
                "angle": angle_name,
                "angleDesc": angle_desc,
                "segment": seg.get("name", ""),
                "expectedCtr": round(base_ctr * (1.12 - i * 0.06), 4),
            }
        )

    best = max(creatives, key=lambda c: c["expectedCtr"]) if creatives else {}
    summary = (
        f"生成 {len(creatives)} 组创意，主推角度「{best.get('angle', '-')}」，"
        f"预估点击率 {round(float(best.get('expectedCtr') or 0) * 100, 2)}%"
    )
    return {"creatives": creatives, "primary": best, "summary": summary}


def rank_products(
    catalog: Optional[List[Dict[str, Any]]] = None,
    goal: Optional[str] = None,
    limit: int = 3,
) -> Dict[str, Any]:
    """选品打分排序：价格竞争力 / 口碑 / 热度 / 目标匹配。"""
    items = [p for p in (catalog or []) if p]
    if not items:
        return {"ranking": [], "recommended": [], "summary": "候选商品池为空，无法选品"}

    goal_key = (goal or "conversion").lower()
    weights = {"price": 0.3, "quality": 0.3, "heat": 0.2, "match": 0.2}
    if goal_key == "awareness":
        weights = {"price": 0.15, "quality": 0.25, "heat": 0.4, "match": 0.2}
    elif goal_key == "roi":
        weights = {"price": 0.4, "quality": 0.3, "heat": 0.15, "match": 0.15}

    ranking: List[Dict[str, Any]] = []
    for p in items:
        price_score = _price_factor(p)
        quality_score = _clamp(float(p.get("rating") or 0) / 5.0, 0.0, 1.0)
        heat_score = _heat_factor(p)
        match_score = _clamp(0.6 + len(p.get("tags") or []) * 0.08, 0.0, 1.0)
        score = (
            price_score * weights["price"]
            + quality_score * weights["quality"]
            + heat_score * weights["heat"]
            + match_score * weights["match"]
        )
        reasons: List[str] = []
        if price_score >= 0.7:
            reasons.append("价格竞争力强")
        if quality_score >= 0.94:
            reasons.append("口碑分高")
        if heat_score >= 0.7:
            reasons.append("销量热度高")
        if not reasons:
            reasons.append("综合表现均衡")
        ranking.append(
            {
                "id": p.get("id"),
                "name": p.get("name"),
                "score": round(score, 4),
                "breakdown": {
                    "price": round(price_score, 3),
                    "quality": round(quality_score, 3),
                    "heat": round(heat_score, 3),
                    "match": round(match_score, 3),
                },
                "reasons": reasons,
            }
        )

    ranking.sort(key=lambda r: r["score"], reverse=True)
    size = max(1, min(int(limit or 3), len(ranking)))
    top = ranking[:size]
    recommended = [r["id"] for r in top]
    summary = (
        f"从 {len(ranking)} 件候选中筛出 {len(top)} 件，"
        f"首选「{top[0].get('name')}」（综合分 {top[0].get('score')}）"
    )
    return {
        "ranking": top,
        "allRanking": ranking,
        "recommended": recommended,
        "weights": weights,
        "summary": summary,
    }


def estimate_roi(
    budget: float,
    cpm: float,
    ctr: Optional[float] = None,
    cvr: Optional[float] = None,
    aov: Optional[float] = None,
) -> Dict[str, Any]:
    """曝光 / 点击 / 转化 / 营收 / ROI 估算。"""
    budget = float(budget or 0)
    cpm = float(cpm or 0) or 10.0
    ctr = float(ctr if ctr is not None else DEFAULT_BENCHMARK["ctr"])
    cvr = float(cvr if cvr is not None else DEFAULT_BENCHMARK["cvr"])
    aov = float(aov if aov is not None else DEFAULT_BENCHMARK["aov"])

    impressions = budget / cpm * 1000 if cpm > 0 else 0
    clicks = impressions * ctr
    conversions = clicks * cvr
    revenue = conversions * aov
    roi = revenue / budget if budget > 0 else 0
    return {
        "budget": round(budget, 2),
        "cpm": round(cpm, 2),
        "ctr": round(ctr, 4),
        "cvr": round(cvr, 4),
        "aov": round(aov, 2),
        "impressions": int(impressions),
        "clicks": int(clicks),
        "conversions": int(conversions),
        "revenue": round(revenue, 2),
        "roi": round(roi, 2),
        "cpc": round(budget / clicks, 2) if clicks > 0 else 0,
        "cpa": round(budget / conversions, 2) if conversions > 0 else 0,
    }


def plan_bidding(
    budget: float,
    benchmark: Optional[Dict[str, Any]] = None,
    selection: Optional[Dict[str, Any]] = None,
    audience: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """出价与预算分配策略。"""
    budget = float(budget or 0) or 1000.0
    benchmark = benchmark or {}
    selection = selection or {}

    base_cpm = float(benchmark.get("cpm") or DEFAULT_BENCHMARK["cpm"])
    competition = float(benchmark.get("competition") or 1.0)
    ctr = float(benchmark.get("ctr") or DEFAULT_BENCHMARK["ctr"])
    cvr = float(benchmark.get("cvr") or DEFAULT_BENCHMARK["cvr"])
    aov = float(benchmark.get("aov") or DEFAULT_BENCHMARK["aov"])

    # 选品质量与受众意图对转化率的修正
    top_score = 0.0
    ranking = selection.get("ranking") or []
    if ranking:
        top_score = float(ranking[0].get("score") or 0)
    quality_lift = 1.0 + max(0.0, top_score - 0.6) * 0.5
    intent = float((audience or {}).get("intentScore") or 70.0)
    intent_lift = 0.85 + intent / 100.0 * 0.35

    adj_ctr = _clamp(ctr * quality_lift, 0.005, 0.12)
    adj_cvr = _clamp(cvr * quality_lift * intent_lift, 0.003, 0.09)
    bid_cpm = round(base_cpm * competition, 2)
    expected = estimate_roi(budget, bid_cpm, adj_ctr, adj_cvr, aov)

    cpc = round(bid_cpm / 1000 / adj_ctr, 2) if adj_ctr > 0 else 0
    days = 7
    daily = round(budget / days, 2)
    # 三段放量：冷启动试探 -> 稳定放量 -> 收割提效
    allocation = [
        {
            "phase": "冷启动",
            "days": 2,
            "share": 0.3,
            "budget": round(budget * 0.3, 2),
            "note": "小预算多点位试跑，跑通素材与人群",
        },
        {
            "phase": "稳定放量",
            "days": 3,
            "share": 0.5,
            "budget": round(budget * 0.5, 2),
            "note": "对高转化创意与人群加价放量",
        },
        {
            "phase": "收割提效",
            "days": 2,
            "share": 0.2,
            "budget": round(budget * 0.2, 2),
            "note": "收窄定向，压 CPM 提 ROI",
        },
    ]
    strategy = {
        "bidType": "oCPM",
        "bidCpm": bid_cpm,
        "bidCpc": cpc,
        "dailyBudget": daily,
        "campaignDays": days,
        "competition": competition,
        "adjustedCtr": round(adj_ctr, 4),
        "adjustedCvr": round(adj_cvr, 4),
        "expected": expected,
        "allocation": allocation,
        "guardrail": {
            "maxCpm": round(bid_cpm * 1.2, 2),
            "minRoi": round(max(1.5, expected["roi"] * 0.7), 2),
            "note": "CPM 超过上限或 ROI 低于下限自动降档",
        },
    }
    summary = (
        f"建议 oCPM 出价 ¥{bid_cpm}/千次曝光，日预算 ¥{daily}（{days} 天），"
        f"预期 ROI {expected['roi']}、转化 {expected['conversions']} 单"
    )
    return {"strategy": strategy, "summary": summary}


# ---------- 统一调用入口 ----------

_LOCAL_TOOLS = {
    "get_products": lambda payload, context: get_products(
        context, category=payload.get("category"), limit=payload.get("limit") or 6
    ),
    "category_benchmark": lambda payload, context: category_benchmark(
        payload.get("category")
    ),
    "build_audience": lambda payload, context: build_audience(
        payload.get("product") or {}
    ),
    "generate_creatives": lambda payload, context: generate_creatives(
        payload.get("product") or {}, payload.get("audience"), payload.get("count") or 3
    ),
    "rank_products": lambda payload, context: rank_products(
        payload.get("catalog") or (context or {}).get("catalog") or [],
        payload.get("goal"),
        payload.get("limit") or 3,
    ),
    "estimate_roi": lambda payload, context: estimate_roi(
        payload.get("budget") or 0,
        payload.get("cpm") or 0,
        payload.get("ctr"),
        payload.get("cvr"),
        payload.get("aov"),
    ),
    "plan_bidding": lambda payload, context: plan_bidding(
        payload.get("budget") or 0,
        payload.get("benchmark"),
        payload.get("selection"),
        payload.get("audience"),
    ),
}


def has_tool(name: str) -> bool:
    return name in _LOCAL_TOOLS


def execute_tool(
    name: str,
    payload: Optional[Dict[str, Any]] = None,
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """执行内置工具。未知工具返回带 error 的结果，不抛异常（编排层需容错）。"""
    fn = _LOCAL_TOOLS.get(name)
    if not fn:
        return {"error": f"未知工具: {name}", "tool": name}
    try:
        return fn(payload or {}, context or {})
    except Exception as e:  # pragma: no cover - 防御性兜底
        return {"error": f"{type(e).__name__}: {e}", "tool": name}
