"""内置技能实现（四个投放 Agent 的领域能力）。

四个技能与 Harness 注册表中的四个 Agent 一一对应：

===================  ==========  ============================  ======================
技能名                 Agent       能力                          归属提示词
===================  ==========  ============================  ======================
audience_analysis     interest    受众建模 + 类目基准           ad_center.interest
creative_generation   creative    多角度创意 + 预估点击率        ad_center.creative
product_selection     selection   候选池打分排序 + ROI 预估      ad_center.selection
bid_optimization      bidding     oCPM 出价 + 预算分阶段        ad_center.bidding
===================  ==========  ============================  ======================

全部计算复用 ``app.harness.toolbox`` 的领域工具：技能只做「编排与组装」，
保证技能单独调用与图内执行结果完全一致。
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from app.harness import toolbox
from app.skills.base import (
    Skill,
    SkillResult,
    budget_of,
    product_of,
    prompt_vars_product,
    upstream_of,
)


class AudienceAnalysisSkill(Skill):
    """受众分析：人群结构、兴趣标签、消费意图分 + 类目基准。"""

    name = "audience_analysis"
    description = (
        "基于商品特征建模目标受众：人群结构、兴趣标签、消费意图分与类目投放基准"
    )
    role = "受众分析专家"
    prompt = "ad_center.interest"
    tools: Tuple[str, ...] = ("build_audience", "category_benchmark")

    def compute(self, payload: Dict[str, Any], context: Dict[str, Any]) -> SkillResult:
        product = product_of(payload)
        audience = toolbox.build_audience(product)
        bench = toolbox.category_benchmark(product.get("category"))
        data: Dict[str, Any] = {**audience, "benchmark": bench}
        return SkillResult(
            data=data, summary=audience.get("summary") or "", tools=list(self.tools)
        )


class CreativeGenerationSkill(Skill):
    """创意生成：多角度标题 / 文案 + 预估点击率。"""

    name = "creative_generation"
    description = (
        "基于受众画像生成多角度广告创意（标题 / 文案 / 投放角度 / 预估点击率）"
    )
    role = "创意策划专家"
    prompt = "ad_center.creative"
    tools: Tuple[str, ...] = ("generate_creatives", "category_benchmark")

    def compute(self, payload: Dict[str, Any], context: Dict[str, Any]) -> SkillResult:
        product = product_of(payload)
        request = payload.get("request") or {}
        # 优先用上游「兴趣推理」的产出；独立调用时自行建模，保证可单跑
        audience = upstream_of(payload, "interest") or toolbox.build_audience(product)
        bench = toolbox.category_benchmark(product.get("category"))
        payload_audience = dict(audience)
        payload_audience["baseCtr"] = bench.get("ctr")
        creative = toolbox.generate_creatives(
            product,
            payload_audience,
            count=int(
                request.get("creativeCount") or payload.get("creativeCount") or 3
            ),
        )
        data: Dict[str, Any] = {**creative, "benchmark": bench}
        return SkillResult(
            data=data, summary=creative.get("summary") or "", tools=list(self.tools)
        )

    def prompt_variables(
        self, result: SkillResult, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        variables = prompt_vars_product(payload)
        audience = upstream_of(payload, "interest") or {}
        primary = ((audience.get("segments") or [{}])[0] or {}).get("name")
        variables["audience"] = primary or "平台泛电商人群"
        return variables


class ProductSelectionSkill(Skill):
    """选品：候选池打分排序 + 最优商品 ROI 预估。"""

    name = "product_selection"
    description = "对候选商品池打分排序，输出主推商品、评分拆解与 ROI 预估"
    role = "电商选品分析师"
    prompt = "ad_center.selection"
    tools: Tuple[str, ...] = ("get_products", "rank_products", "estimate_roi")

    def compute(self, payload: Dict[str, Any], context: Dict[str, Any]) -> SkillResult:
        product = product_of(payload)
        request = payload.get("request") or {}
        category = product.get("category")
        budget = budget_of(payload)

        pool = toolbox.get_products(context, category=category, limit=6)
        ranked = toolbox.rank_products(
            catalog=pool.get("items") or [],
            goal=request.get("goal"),
            limit=3,
        )
        bench = toolbox.category_benchmark(category)

        top = (ranked.get("ranking") or [{}])[0]
        lift = 1.0 + max(0.0, float(top.get("score") or 0.6) - 0.6) * 0.5
        roi = toolbox.estimate_roi(
            budget=budget,
            cpm=bench.get("cpm"),
            ctr=float(bench.get("ctr") or 0) * lift,
            cvr=float(bench.get("cvr") or 0) * lift,
            aov=bench.get("aov"),
        )

        data: Dict[str, Any] = {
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
        return SkillResult(data=data, summary=summary, tools=list(self.tools))

    def prompt_variables(
        self, result: SkillResult, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        variables = prompt_vars_product(payload)
        names: List[str] = [
            str(item.get("name"))
            for item in (result.data.get("ranking") or [])[:3]
            if item.get("name")
        ]
        variables["products"] = "、".join(names) or variables["product"]
        return variables


class BidOptimizationSkill(Skill):
    """出价优化：oCPM 出价 + 预算分阶段分配 + 止损护栏。"""

    name = "bid_optimization"
    description = "结合预算、类目竞争度与预期转化，给出 oCPM 出价、预算分阶段与止损护栏"
    role = "竞价优化师"
    prompt = "ad_center.bidding"
    tools: Tuple[str, ...] = ("category_benchmark", "estimate_roi", "plan_bidding")

    def compute(self, payload: Dict[str, Any], context: Dict[str, Any]) -> SkillResult:
        product = product_of(payload)
        budget = budget_of(payload)
        selection = upstream_of(payload, "selection")
        audience = upstream_of(payload, "interest")
        bench = toolbox.category_benchmark(product.get("category"))
        plan = toolbox.plan_bidding(
            budget=budget,
            benchmark=bench,
            selection=selection,
            audience=audience,
        )
        strategy = plan.get("strategy") or {}
        data: Dict[str, Any] = {
            "strategy": strategy,
            "benchmark": bench,
            "expected": strategy.get("expected") or {},
            "secondPass": int(payload.get("passIndex") or 0) > 0,
        }
        return SkillResult(
            data=data, summary=plan.get("summary") or "", tools=list(self.tools)
        )

    def prompt_variables(
        self, result: SkillResult, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        variables = prompt_vars_product(payload)
        bench = result.data.get("benchmark") or {}
        request = payload.get("request") or {}
        variables["targetRoi"] = request.get("targetRoi") or 1.5
        variables["benchmark"] = (
            f"CPM ¥{bench.get('cpm')}、CTR {bench.get('ctr')}、"
            f"CVR {bench.get('cvr')}、竞争度 {bench.get('competition')}"
        )
        return variables


SKILL_INSTANCES: Tuple[Skill, ...] = (
    AudienceAnalysisSkill(),
    CreativeGenerationSkill(),
    ProductSelectionSkill(),
    BidOptimizationSkill(),
)


def default_skill_map() -> Dict[str, Skill]:
    return {skill.name: skill for skill in SKILL_INSTANCES}


__all__ = [
    "AudienceAnalysisSkill",
    "CreativeGenerationSkill",
    "ProductSelectionSkill",
    "BidOptimizationSkill",
    "SKILL_INSTANCES",
    "default_skill_map",
]
