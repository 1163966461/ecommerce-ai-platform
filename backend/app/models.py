"""数据库 ORM 模型（MySQL）。

嵌套结构（商品参数、评价维度、Agent 指标/日志、受众画像、投放指标、推广步骤等）
使用 MySQL JSON 字段存储，与前端 TypeScript 类型一一对应。
"""

from sqlalchemy import Column, Float, Integer, String, Text
from sqlalchemy.dialects.mysql import JSON

from app.database import Base

# 兼容 SQLite（用于本地冒烟测试）：非 MySQL 方言时回退到通用 JSON
from sqlalchemy import JSON as GenericJSON

JSONType = JSON().with_variant(GenericJSON, "sqlite")


def to_dict(obj) -> dict:
    """将 ORM 对象转为字典（列名 -> 值）。"""
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns}


class Product(Base):
    """商品表 —— 对应前端类型 Product。"""

    __tablename__ = "products"

    id = Column(String(32), primary_key=True)
    name = Column(String(255), nullable=False, comment="商品名称")
    image = Column(String(512), nullable=False, default="", comment="主图 URL")
    price = Column(Float, nullable=False, comment="现价")
    original_price = Column(Float, nullable=False, comment="原价")
    category = Column(String(64), nullable=False, index=True, comment="类目")
    brand = Column(String(64), nullable=False, comment="品牌")
    rating = Column(Float, nullable=False, default=0, comment="评分")
    review_count = Column(Integer, nullable=False, default=0, comment="评价数")
    sales_count = Column(Integer, nullable=False, default=0, comment="销量")
    specs = Column(JSONType, nullable=False, default=dict, comment="参数字典")
    tags = Column(JSONType, nullable=False, default=list, comment="标签列表")
    shop = Column(String(128), nullable=False, default="", comment="店铺名")


class Review(Base):
    """商品评价表 —— 对应前端类型 Review / ReviewAspect。"""

    __tablename__ = "reviews"

    id = Column(String(32), primary_key=True)
    product_id = Column(String(32), nullable=False, index=True, comment="关联商品 ID")
    user_name = Column(String(64), nullable=False, comment="评价人昵称")
    avatar = Column(String(512), nullable=False, default="", comment="头像 URL")
    rating = Column(Integer, nullable=False, default=5, comment="星级 1-5")
    content = Column(Text, nullable=False, comment="评价内容")
    images = Column(JSONType, nullable=False, default=list, comment="晒图列表")
    created_at = Column(String(19), nullable=False, comment="评价日期")
    sentiment = Column(
        String(16),
        nullable=False,
        default="neutral",
        comment="positive/negative/neutral",
    )
    aspects = Column(JSONType, nullable=False, default=list, comment="AI 维度拆解结果")


class PriceAlert(Base):
    """降价提醒表 —— 对应前端类型 PriceAlert。"""

    __tablename__ = "price_alerts"

    id = Column(String(32), primary_key=True)
    product_id = Column(String(32), nullable=False, index=True, comment="关联商品 ID")
    product_name = Column(
        String(255), nullable=False, comment="商品名称（冗余，便于展示）"
    )
    product_image = Column(
        String(512), nullable=False, default="", comment="商品图 URL"
    )
    current_price = Column(Float, nullable=False, comment="当前价")
    target_price = Column(Float, nullable=False, comment="目标价")
    lowest_price = Column(Float, nullable=False, comment="历史最低价")
    history_prices = Column(
        JSONType, nullable=False, default=list, comment="价格历史 [{date, price}]"
    )
    status = Column(
        String(16), nullable=False, default="active", comment="active/triggered/expired"
    )
    created_at = Column(String(19), nullable=False, comment="创建日期")


class Agent(Base):
    """投放 Agent 表 —— 对应前端类型 Agent / AgentMetric / AgentLog。"""

    __tablename__ = "agents"

    id = Column(String(32), primary_key=True)
    name = Column(String(64), nullable=False, comment="Agent 名称")
    type = Column(
        String(16), nullable=False, comment="interest/creative/product/bidding"
    )
    status = Column(
        String(16),
        nullable=False,
        default="idle",
        comment="idle/running/completed/error",
    )
    description = Column(String(512), nullable=False, default="", comment="职责描述")
    icon = Column(String(32), nullable=False, default="bot", comment="图标标识")
    metrics = Column(JSONType, nullable=False, default=list, comment="运行指标列表")
    logs = Column(JSONType, nullable=False, default=list, comment="运行日志列表")


class Campaign(Base):
    """投放计划表 —— 对应前端类型 CampaignPlan / TargetAudience / CampaignMetrics / AgentResult。"""

    __tablename__ = "campaigns"

    id = Column(String(32), primary_key=True)
    name = Column(String(128), nullable=False, comment="计划名称")
    status = Column(
        String(16),
        nullable=False,
        default="draft",
        comment="draft/running/paused/completed",
    )
    budget = Column(Float, nullable=False, default=0, comment="总预算")
    spent = Column(Float, nullable=False, default=0, comment="已消耗")
    start_date = Column(String(10), nullable=False, comment="开始日期")
    end_date = Column(String(10), nullable=False, comment="结束日期")
    target_audience = Column(
        JSONType, nullable=False, default=dict, comment="目标受众画像"
    )
    products = Column(
        JSONType, nullable=False, default=list, comment="关联商品列表（快照）"
    )
    metrics = Column(JSONType, nullable=False, default=dict, comment="投放指标")
    agent_results = Column(
        JSONType, nullable=False, default=list, comment="四大 Agent 执行结果"
    )


class DailyMetric(Base):
    """日投放指标表 —— 数据看板时间序列 / 漏斗 / 环比的真实数据源。

    每个投放计划按天一行，记录当天的曝光、点击、加购、转化、消耗与 GMV；
    数据看板接口对这张表做聚合，因此看板上的趋势与漏斗全部来自库内真实数据。
    """

    __tablename__ = "daily_metrics"

    id = Column(String(40), primary_key=True)
    campaign_id = Column(
        String(32), nullable=False, index=True, comment="关联投放计划 ID"
    )
    date = Column(String(10), nullable=False, index=True, comment="日期 YYYY-MM-DD")
    impressions = Column(Integer, nullable=False, default=0, comment="当天曝光量")
    clicks = Column(Integer, nullable=False, default=0, comment="当天点击量")
    add_to_cart = Column(Integer, nullable=False, default=0, comment="当天加购量")
    conversions = Column(Integer, nullable=False, default=0, comment="天下单量")
    cost = Column(Float, nullable=False, default=0, comment="当天消耗")
    gmv = Column(Float, nullable=False, default=0, comment="当天成交额")


class PromoteTask(Base):
    """一键推广任务表 —— 对应前端类型 PromoteTask / PromoteStep。"""

    __tablename__ = "promote_tasks"

    id = Column(String(32), primary_key=True)
    status = Column(
        String(16),
        nullable=False,
        default="idle",
        comment="idle/analyzing/planning/executing/completed/failed",
    )
    current_step = Column(Integer, nullable=False, default=0, comment="当前步骤序号")
    total_steps = Column(Integer, nullable=False, default=5, comment="总步骤数")
    steps = Column(JSONType, nullable=False, default=list, comment="步骤明细列表")
    result = Column(JSONType, nullable=True, comment="完成后生成的投放计划")
    created_at = Column(String(40), nullable=False, comment="创建时间")
