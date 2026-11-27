"""Pydantic 请求/响应模型。

API 响应统一遵循项目约定：{ success: boolean, data?: any, error?: string }
前端字段为驼峰命名，序列化层负责下划线 -> 驼峰转换。
"""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ---------- 通用响应 ----------


class ApiResponse(BaseModel):
    success: bool = True
    data: Optional[Any] = None
    error: Optional[str] = None


# ---------- 请求体 ----------


class CompareRequest(BaseModel):
    # 数量校验放在路由层完成，以返回与原版一致的 error 文案而非 422
    ids: List[str] = Field(..., description="待对比商品 ID 列表（至少 2 个）")


class ChatRequest(BaseModel):
    message: str = Field(..., description="用户消息内容")
    sessionId: Optional[str] = Field(
        None, description="会话 ID（前端生成，用于多轮记忆；不传则单轮对话）"
    )


class PriceAlertRequest(BaseModel):
    productId: str
    targetPrice: float = Field(..., gt=0)


class AgentActionRequest(BaseModel):
    agentId: str
    action: str = Field(..., description="start / stop / run")
    productId: Optional[str] = Field(
        None, description="run 时的目标商品；不传取库中首个商品"
    )
    budget: Optional[float] = Field(None, gt=0, description="run 时的推广预算")
    goal: Optional[str] = Field(None, description="run 时的优化目标；默认 conversion")
    maxSteps: Optional[int] = Field(
        None, ge=1, description="run 时的编排步数上限（护栏）"
    )


class AgentRunRequest(BaseModel):
    """编排图执行参数（POST /api/agents/run）。"""

    productId: Optional[str] = Field(
        None, description="目标商品 ID；不传取库中首个商品"
    )
    budget: Optional[float] = Field(
        None, gt=0, description="推广预算；不传用编排默认值"
    )
    goal: Optional[str] = Field(None, description="优化目标；默认 conversion")
    mode: Optional[str] = Field(
        None, description="编排模式：full / audience / creative / selection / bidding"
    )
    agents: Optional[List[str]] = Field(
        None, description="显式指定要执行的 Agent key 列表"
    )
    skip: Optional[List[str]] = Field(None, description="要跳过的 Agent key 列表")
    maxSteps: Optional[int] = Field(None, ge=1, description="编排步数上限（护栏）")
    optimize: bool = Field(False, description="是否开启 ROI 优化回路")
    targetRoi: Optional[float] = Field(None, gt=0, description="优化目标 ROI")


class PromoteRequest(BaseModel):
    productId: str
    budget: float = Field(..., gt=0)
