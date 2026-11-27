"""AI 对话接口。

能力（配合 app/services/chat_core.py 的对话流水线）：
1. 多轮记忆：请求带 sessionId，后端按会话保存上下文（内存实现，见 services/memory.py）。
2. Function Calling：模型可自主调用 get_products 查真实商品库。
3. 流式输出：POST /api/chat?stream=1 返回 SSE（text/event-stream），前端逐字渲染。
4. 成本观测：GET /api/llm/stats 返回大模型累计调用统计。
5. 优雅降级：无 ZHIPU_API_KEY 时全部走内置模拟，接口形态不变。

SSE 事件格式（每行 data: {...}，事件间空行分隔）：
    data: {"type":"delta","content":"..."}    增量文本
    data: {"type":"products","data":[...]}     商品卡片
    data: {"type":"done"}                       结束
    data: {"type":"error","error":"..."}        出错
"""

import json
import time

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ChatRequest
from app.services import memory
from app.services.chat_core import run_chat
from app.services.llm import get_llm_stats

router = APIRouter(prefix="/api/chat", tags=["chat"])


def _now_iso() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _ssen(event: dict) -> str:
    """把事件 dict 编码成一条 SSE 消息。"""
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@router.post("")
def send_message(body: ChatRequest, request: Request, db: Session = Depends(get_db)):
    message = (body.message or "").strip()
    if not message:
        return {"success": False, "error": "消息内容不能为空"}

    # 判断是否请求流式（query 参数或 Accept 头）
    is_stream = (
        request.query_params.get("stream") == "1"
        or request.headers.get("accept", "") == "text/event-stream"
    )

    # 多轮记忆：历史消息（不传 sessionId 则为单轮对话）
    session_id = body.sessionId
    history = memory.get_history(session_id) if session_id else []

    if is_stream:
        return _stream_chat(db, message, history, session_id)

    # ---- 非流式：一次返回完整 JSON ----
    result = run_chat(db, message, history, stream=False)
    if session_id:
        for msg in result["messages"]:
            memory.append_message(session_id, msg["role"], msg["content"])

    return {
        "success": True,
        "data": {
            "id": f"msg-{int(time.time() * 1000)}",
            "role": "assistant",
            "content": result["content"],
            "timestamp": _now_iso(),
            "productRecommendations": result["products"],
            "llmUsed": result["llm_used"],
            "toolUsed": result["tool_used"],
        },
    }


def _stream_chat(db: Session, message: str, history: list, session_id: str):
    """SSE 流式响应：消费对话流水线的事件生成器，逐块推给前端。"""
    msg_id = f"msg-{int(time.time() * 1000)}"

    def event_stream():
        # 先推送一条元信息（消息 id / 时间戳）
        yield _ssen({"type": "meta", "id": msg_id, "timestamp": _now_iso()})

        full_content = ""
        for event in run_chat(db, message, history, stream=True):
            if event["type"] == "delta":
                full_content += event["content"]
                yield _ssen({"type": "delta", "content": event["content"]})
            elif event["type"] == "products":
                yield _ssen({"type": "products", "data": event["data"]})
            elif event["type"] == "error":
                yield _ssen({"type": "error", "error": event["error"]})
        # 流式结束：本轮完整消息写回记忆（保持多轮上下文）
        if session_id:
            memory.append_message(session_id, "user", message)
            memory.append_message(session_id, "assistant", full_content)
        yield _ssen({"type": "done"})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------- 大模型调用统计（成本观测教学演示） ----------


@router.get("/stats", tags=["llm"])
def llm_stats():
    """返回大模型累计调用统计（次数 / token / 耗时 / 错误 / 重试）。"""
    return {"success": True, "data": get_llm_stats()}
