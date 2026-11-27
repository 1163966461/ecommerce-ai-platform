"""数据看板聚合服务。

看板上的每一个数字都来自库内真实数据，没有任何写死的标量：

* 时间序列 / 转化漏斗 / 环比 —— 由每日投放指标（``DailyMetric``）聚合；
* 受众画像 —— 由投放计划（``Campaign``）的目标受众按预估触达加权聚合；
* 最近动态 —— 由 Agent 运行日志按时间倒序聚合。
"""

from sqlalchemy.orm import Session

from app.models import Agent, Campaign, DailyMetric

WEEKDAY_LABELS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
TREND_POINTS = 12
DAILY_POINTS = 7
ACTIVITY_LIMIT = 5


def _mmdd(day: str) -> str:
    """`2024-01-25` -> `01-25`。"""
    return day[5:10] if len(day) >= 10 else day


def _weekday_label(day: str) -> str:
    """把日期映射为 `周一`~`周日`，解析失败时退回 `MM-DD`。"""
    try:
        y, m, d = (int(x) for x in day.split("-"))
        from datetime import date as _date

        return WEEKDAY_LABELS[_date(y, m, d).weekday()]
    except Exception:
        return _mmdd(day)


def _pct(cur: float, prev: float) -> dict:
    """环比百分比，返回 ``{"change": "+1.2%", "trend": "up"}``。"""
    if not prev:
        return {"change": "0", "trend": "up"}
    diff = (cur - prev) / abs(prev) * 100
    return {"change": f"{diff:+.1f}%", "trend": "up" if diff >= 0 else "down"}


def _delta(cur: float, prev: float, digits: int = 1, suffix: str = "") -> dict:
    """同口径差值（用于点击率/ROI 这类比率指标）。"""
    diff = cur - (prev or 0)
    return {
        "change": f"{diff:+.{digits}f}{suffix}",
        "trend": "up" if diff >= 0 else "down",
    }


def _audience(campaigns: list) -> dict:
    """按预估触达加权的受众画像：年龄分布 / 性别比例 / 兴趣 TOP5。"""
    age_weight: dict = {}
    interest_weight: dict = {}
    male = 0.0
    female = 0.0
    reach_total = 0.0

    for c in campaigns:
        aud = c.target_audience or {}
        reach = float(aud.get("estimatedReach") or 0)
        if reach <= 0:
            continue
        reach_total += reach

        breakdown = aud.get("ageBreakdown")
        if breakdown:
            for item in breakdown:
                key = item.get("range")
                if not key:
                    continue
                age_weight[key] = age_weight.get(key, 0.0) + (
                    reach * float(item.get("percent") or 0) / 100
                )
        else:
            lo_hi = aud.get("ageRange") or []
            if len(lo_hi) == 2:
                key = f"{lo_hi[0]}-{lo_hi[1]}"
                age_weight[key] = age_weight.get(key, 0.0) + reach

        ratio = aud.get("genderRatio")
        if ratio:
            male += reach * float(ratio.get("male") or 0) / 100
            female += reach * float(ratio.get("female") or 0) / 100
        else:
            gender = aud.get("gender")
            if gender == "male":
                male += reach
            elif gender == "female":
                female += reach
            else:
                male += reach / 2
                female += reach / 2

        for tag in aud.get("interests") or []:
            interest_weight[tag] = interest_weight.get(tag, 0.0) + reach

    age = []
    if reach_total:
        for key, weight in age_weight.items():
            age.append(
                {"range": key, "percent": int(round(weight / reach_total * 100))}
            )
        age.sort(key=lambda x: x["percent"], reverse=True)
        total_percent = sum(x["percent"] for x in age)
        if age and total_percent != 100:
            age[0]["percent"] += 100 - total_percent

    if reach_total:
        male_pct = int(round(male / reach_total * 100))
    else:
        male_pct = 50
    gender = {"male": male_pct, "female": 100 - male_pct}

    interests = [
        tag
        for tag, _ in sorted(
            interest_weight.items(), key=lambda kv: kv[1], reverse=True
        )
    ][:5]

    return {"age": age, "gender": gender, "interests": interests}


def _activities(db: Session, limit: int = ACTIVITY_LIMIT) -> list:
    """汇总各 Agent 的运行日志，按时间倒序取最近若干条。"""
    collected = []
    for agent in db.query(Agent).all():
        for log in agent.logs or []:
            ts = str(log.get("timestamp") or "")
            level = log.get("level") or "info"
            if level not in ("success", "info", "warn", "error"):
                level = "info"
            collected.append((ts, level, f"{agent.name} · {log.get('message') or ''}"))
    collected.sort(key=lambda x: x[0], reverse=True)

    out = []
    for ts, level, text in collected[:limit]:
        out.append(
            {"time": ts[5:16] if len(ts) >= 16 else ts, "text": text, "type": level}
        )
    return out


def build_dashboard(db: Session) -> dict:
    """聚合出前端数据看板需要的全部字段。"""
    rows = db.query(DailyMetric).all()
    campaigns = db.query(Campaign).all()

    total_gmv = sum(r.gmv or 0 for r in rows)
    total_cost = sum(r.cost or 0 for r in rows)
    total_orders = sum(r.conversions or 0 for r in rows)
    total_impressions = sum(r.impressions or 0 for r in rows)
    total_clicks = sum(r.clicks or 0 for r in rows)
    total_cart = sum(r.add_to_cart or 0 for r in rows)
    active_campaigns = sum(1 for c in campaigns if c.status == "running")
    avg_roi = round(total_gmv / total_cost, 2) if total_cost else 0.0

    by_date: dict = {}
    for r in rows:
        bucket = by_date.setdefault(
            r.date,
            {
                "impressions": 0,
                "clicks": 0,
                "cart": 0,
                "conversions": 0,
                "cost": 0.0,
                "gmv": 0.0,
            },
        )
        bucket["impressions"] += r.impressions or 0
        bucket["clicks"] += r.clicks or 0
        bucket["cart"] += r.add_to_cart or 0
        bucket["conversions"] += r.conversions or 0
        bucket["cost"] += r.cost or 0
        bucket["gmv"] += r.gmv or 0

    dates = sorted(by_date)
    latest = by_date.get(dates[-1]) if dates else None
    prev = by_date.get(dates[-2]) if len(dates) >= 2 else None

    def _ctr(bucket) -> float:
        if not bucket or not bucket["impressions"]:
            return 0.0
        return bucket["clicks"] / bucket["impressions"] * 100

    def _cvr(bucket) -> float:
        if not bucket or not bucket["clicks"]:
            return 0.0
        return bucket["conversions"] / bucket["clicks"] * 100

    today_visitors = int(latest["clicks"]) if latest else 0
    conversion_rate = round(_cvr(latest), 1)
    latest_gmv = latest["gmv"] if latest else 0.0
    prev_gmv = prev["gmv"] if prev else 0.0
    latest_roi = (
        round(latest_gmv / latest["cost"], 2) if latest and latest["cost"] else 0.0
    )
    prev_roi = round(prev_gmv / prev["cost"], 2) if prev and prev["cost"] else 0.0

    trend_dates = dates[-TREND_POINTS:]
    gmv_trend = {
        "labels": [_mmdd(d) for d in trend_dates],
        "values": [round(by_date[d]["gmv"] / 10000, 1) for d in trend_dates],
    }
    ctr_trend = {
        "labels": [_mmdd(d) for d in trend_dates],
        "values": [round(_ctr(by_date[d]), 1) for d in trend_dates],
    }
    daily_dates = dates[-DAILY_POINTS:]
    daily_gmv = {
        "labels": [_weekday_label(d) for d in daily_dates],
        "values": [round(by_date[d]["gmv"] / 10000, 1) for d in daily_dates],
    }

    key_metrics = [
        {
            "key": "impressions",
            "label": "总曝光",
            "value": f"{total_impressions / 10000:.1f}万",
            "change": _pct(
                latest["impressions"] if latest else 0,
                prev["impressions"] if prev else 0,
            )["change"],
            "trend": _pct(
                latest["impressions"] if latest else 0,
                prev["impressions"] if prev else 0,
            )["trend"],
        },
        {
            "key": "ctr",
            "label": "点击率",
            "value": f"{(total_clicks / total_impressions * 100) if total_impressions else 0:.1f}%",
            "change": _delta(_ctr(latest), _ctr(prev), 1, "pp")["change"],
            "trend": _delta(_ctr(latest), _ctr(prev), 1, "pp")["trend"],
        },
        {
            "key": "gmv",
            "label": "GMV",
            "value": f"¥{total_gmv / 10000:.2f}万",
            "change": _pct(latest_gmv, prev_gmv)["change"],
            "trend": _pct(latest_gmv, prev_gmv)["trend"],
        },
        {
            "key": "roi",
            "label": "ROI",
            "value": f"{avg_roi:.2f}",
            "change": _delta(latest_roi, prev_roi, 2)["change"],
            "trend": _delta(latest_roi, prev_roi, 2)["trend"],
        },
    ]

    funnel_pairs = [
        ("曝光", total_impressions),
        ("点击", total_clicks),
        ("加购", total_cart),
        ("下单", total_orders),
    ]
    funnel = []
    for i, (label, value) in enumerate(funnel_pairs):
        if i == 0:
            percent = 100.0
        else:
            prev_value = funnel_pairs[i - 1][1]
            percent = round(value / prev_value * 100, 1) if prev_value else 0.0
        funnel.append({"label": label, "value": int(value), "percent": percent})

    if trend_dates:
        range_label = f"最近 {len(trend_dates)} 天（{_mmdd(trend_dates[0])} ~ {_mmdd(trend_dates[-1])}）"
    else:
        range_label = "暂无投放数据"

    deltas = {
        "totalGMV": _pct(latest_gmv, prev_gmv),
        "totalOrders": _pct(
            latest["conversions"] if latest else 0, prev["conversions"] if prev else 0
        ),
        "activeCampaigns": {"change": "0", "trend": "up"},
        "avgROI": _delta(latest_roi, prev_roi, 2),
        "todayVisitors": _pct(
            latest["clicks"] if latest else 0, prev["clicks"] if prev else 0
        ),
        "conversionRate": _delta(_cvr(latest), _cvr(prev), 1, "pp"),
    }

    return {
        "totalGMV": round(total_gmv, 2),
        "totalOrders": int(total_orders),
        "activeCampaigns": active_campaigns,
        "avgROI": avg_roi,
        "todayVisitors": today_visitors,
        "conversionRate": conversion_rate,
        "rangeLabel": range_label,
        "gmvTrend": gmv_trend,
        "ctrTrend": ctr_trend,
        "dailyGMV": daily_gmv,
        "keyMetrics": key_metrics,
        "funnel": funnel,
        "audience": _audience(campaigns),
        "activities": _activities(db),
        "deltas": deltas,
    }
