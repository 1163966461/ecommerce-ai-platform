"""评价分析接口。

分析结果始终来自库内真实评价：先按评价的情感倾向与细项（aspects）统计出
好/中/差评占比与正负关键词 TOP5，再在大模型可用时用 GLM 结果覆盖；
未配置 Key 或解析失败时保留真实统计，不再返回任何预置结论。
"""

import json
import re
from collections import Counter

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Review
from app.prompts import render_prompt
from app.serializers import review_public
from app.services.llm import chat_glm

router = APIRouter(prefix="/api/reviews", tags=["reviews"])


def _analysis_from_reviews(review_objs: list) -> dict:
    """按真实评价的情感倾向与细项统计出分析结果。"""
    total = len(review_objs)
    if not total:
        return {
            "positive": 0,
            "negative": 0,
            "neutral": 0,
            "topPositive": [],
            "topNegative": [],
            "total": 0,
        }

    counts = {"positive": 0, "negative": 0, "neutral": 0}
    pos_labels: Counter = Counter()
    neg_labels: Counter = Counter()

    for r in review_objs:
        sentiment = r.get("sentiment")
        if sentiment not in counts:
            sentiment = "neutral"
        counts[sentiment] += 1
        for aspect in r.get("aspects") or []:
            label = aspect.get("label")
            if not label:
                continue
            if aspect.get("sentiment") == "positive":
                pos_labels[label] += 1
            elif aspect.get("sentiment") == "negative":
                neg_labels[label] += 1

    percents = {k: int(round(v / total * 100)) for k, v in counts.items()}
    drift = 100 - sum(percents.values())
    if drift:
        # 把舍入误差补回占比最大的类别，保证三项合计恰为 100
        biggest = max(percents, key=lambda k: percents[k])
        percents[biggest] = max(0, percents[biggest] + drift)

    return {
        "positive": percents["positive"],
        "negative": percents["negative"],
        "neutral": percents["neutral"],
        "topPositive": [w for w, _ in pos_labels.most_common(5)],
        "topNegative": [w for w, _ in neg_labels.most_common(5)],
        "total": total,
    }


def _llm_analysis(reviews_text: str, fallback: dict | None = None) -> dict:
    """调用 GLM 在真实统计的基础上生成分析 JSON；失败返回 None。

    使用 response_format={"type":"json_object"} 让模型保证输出合法 JSON，
    正则抽取仅作最终兜底（某些兼容模式可能不生效）。未提供 fallback 时，
    只返回模型确实给出的字段。
    """
    prompt = render_prompt("review_analysis.user", reviews=reviews_text)
    text = chat_glm(
        [
            {
                "role": "system",
                "content": render_prompt("review_analysis.system")["system"],
            },
            {"role": "user", "content": prompt["user"]},
        ],
        temperature=0.2,
        max_tokens=300,
        response_format={"type": "json_object"},
    )
    if not text:
        return None
    try:
        m = re.search(r"\{.*\}", text, re.S)  # 容错：只取第一对花括号内的内容
        if not m:
            return None
        parsed = json.loads(m.group())
        # 只取契约内字段，其余忽略；缺字段时保留真实统计值
        result = dict(fallback or {})
        for key in ("positive", "negative", "neutral"):
            if isinstance(parsed.get(key), (int, float)):
                result[key] = int(parsed[key])
        for key in ("topPositive", "topNegative"):
            if isinstance(parsed.get(key), list):
                result[key] = [str(x) for x in parsed[key]][:5]
        return result or None
    except (json.JSONDecodeError, ValueError):
        return None


@router.get("")
def get_reviews(productId: str = Query(None), db: Session = Depends(get_db)):
    if not productId:
        return {"success": False, "error": "缺少商品ID"}

    reviews = db.query(Review).filter(Review.product_id == productId).all()
    review_objs = [review_public(r) for r in reviews]

    # 1. 先用库内真实评价统计出基础分析
    analysis = _analysis_from_reviews(review_objs)

    # 2. 大模型可用时在其基础上覆盖，不可用则保留真实统计
    if review_objs:
        reviews_text = "\n".join(
            f"- [{r['sentiment']}] {r['content']}" for r in review_objs[:10]
        )
        llm_result = _llm_analysis(reviews_text, fallback=analysis)
        if llm_result:
            analysis = llm_result

    return {
        "success": True,
        "data": {
            "reviews": review_objs,
            "analysis": analysis,
        },
    }
