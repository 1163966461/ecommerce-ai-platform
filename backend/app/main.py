"""FastAPI 应用入口。

启动方式：
    uvicorn app.main:app --reload --port 8000
接口文档（自动生成）：
    http://localhost:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, SessionLocal, engine, get_db
from app.services.dashboard import build_dashboard
from app.routers import (
    agents,
    campaigns,
    chat,
    price_alerts,
    products,
    promote,
    reviews,
    system,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """启动时建表 + 按需灌入种子数据。"""
    # 导入模型以确保它们注册到 Base.metadata
    from app import models  # noqa: F401
    from app.seed import seed_if_empty

    Base.metadata.create_all(bind=engine)
    if settings.AUTO_SEED:
        db = SessionLocal()
        try:
            seed_if_empty(db)
        finally:
            db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description=(
        "电商 AI 智能商业平台 Python 后端"
        "（FastAPI + MySQL + SQLAlchemy + LangGraph 编排 Harness）"
    ),
    lifespan=lifespan,
)

# CORS：允许本地 Vue 前端跨域调用
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(products.router)
app.include_router(chat.router)
app.include_router(reviews.router)
app.include_router(price_alerts.router)
app.include_router(agents.router)
app.include_router(campaigns.router)
app.include_router(promote.router)
app.include_router(system.router)


@app.get("/api/dashboard/stats", tags=["dashboard"])
def dashboard_stats(db: Session = Depends(get_db)):
    """首页 / 数据看板概览（对应前端 dashboardService.getStats）。

    全部字段由库内每日投放指标、投放计划与 Agent 日志实时聚合，不含写死数据。
    """
    return {"success": True, "data": build_dashboard(db)}


@app.get("/")
def root():
    return {"success": True, "data": {"service": settings.APP_NAME, "docs": "/docs"}}
