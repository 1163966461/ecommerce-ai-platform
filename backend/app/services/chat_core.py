"""AI 购物助手对话核心流水线。

编排一次完整对话：
1. 组装 messages：system 提示词 + 会话历史（多轮记忆）+ 当前用户消息
2. 携带工具 get_products 调用 GLM（Function Calling）：模型自主决定是否查商品库
3. 若模型请求工具：执行真实数据库查询，把结果回填给模型，再生成最终回答
4. 支持流式：最终回答逐块产出，商品卡片单独推送
5. 优雅降级：无 Key / 调用失败时按意图用**商品库真实数据**生成文案与商品卡片

本模块与 FastAPI 路由解耦：路由只负责 HTTP 传输，业务编排都在这里。
"""

from fastapi import Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Product
from app.prompts import get_tool, render_system
from app.serializers import product_public
from app.services.llm import chat_glm

MAX_TOOL_ROUNDS = 2  # Function Calling 最多循环轮数，防止模型无限调用工具

# ---------- 降级话术（真实大模型不可用时） ----------
# 说明：降级时不再使用写死的商品名与价格，全部文案由商品库真实数据生成。
FALLBACK_DEFAULT = "我是您的AI购物助手，可以帮您推荐商品、对比参数、分析评价、设置降价提醒。请告诉我您的需求！"

_RECOMMEND_KEYS = ("推荐", "商品", "买", "选", "耳机", "手表", "键盘", "炸锅", "鞋")
_COMPARE_KEYS = ("比价", "对比", "比较", "哪个", "哪款")
_DISCOUNT_KEYS = ("降价", "优惠", "折扣", "便宜", "促销", "划算")


def _discount_label(p) -> str:
    """折扣文案：`¥199 / 原价 ¥399（5.0 折）`。"""
    if not p.original_price:
        return f"¥{p.price}"
    ratio = round(p.price / p.original_price * 10, 1)
    return f"原价 ¥{p.original_price} → 现价 ¥{p.price}（{ratio} 折）"


def _fallback_recommend(db: Session):
    """按真实销量推荐 TOP3 商品。"""
    products = db.query(Product).order_by(Product.sales_count.desc()).limit(3).all()
    if not products:
        return FALLBACK_DEFAULT, None
    lines = ["根据您的需求，我从商品库里挑出这几款热销商品：", ""]
    for i, p in enumerate(products, 1):
        tags = "、".join(p.tags or [])
        suffix = f"｜{tags}" if tags else ""
        lines.append(
            f"{i}. **{p.name}** —— ¥{p.price}（原价 ¥{p.original_price}），"
            f"评分 {p.rating}，销量 {p.sales_count}{suffix}"
        )
    lines.extend(["", "您对哪款感兴趣？我可以帮您对比参数或分析评价。"])
    return "\n".join(lines), [product_public(p) for p in products]


def _fallback_compare(db: Session):
    """按真实评分/销量取热门商品做对比。"""
    products = (
        db.query(Product)
        .order_by(Product.rating.desc(), Product.sales_count.desc())
        .limit(3)
        .all()
    )
    if not products:
        return FALLBACK_DEFAULT, None
    best = min(
        products, key=lambda p: p.price / p.original_price if p.original_price else 1
    )
    lines = ["我按评分与销量取了同品类热门商品做对比：", ""]
    for p in products:
        lines.append(
            f"- **{p.name}**：{_discount_label(p)}，评分 {p.rating}，"
            f"评价 {p.review_count} 条，销量 {p.sales_count}"
        )
    lines.extend(
        [
            "",
            f"综合折扣力度来看，{best.name}（{_discount_label(best)}）更值得优先考虑。",
        ]
    )
    return "\n".join(lines), [product_public(p) for p in products]


def _fallback_discount(db: Session):
    """列出真实在售的降价商品（按折扣力度排序）。"""
    candidates = db.query(Product).filter(Product.original_price > Product.price).all()
    products = sorted(
        candidates,
        key=lambda p: p.price / p.original_price if p.original_price else 1,
    )[:3]
    if not products:
        return FALLBACK_DEFAULT, None
    lines = ["当前在架商品的降价信息（按折扣力度排序）：", ""]
    for p in products:
        lines.append(f"- **{p.name}**：{_discount_label(p)}")
    lines.extend(["", "需要我为哪个商品设置降价提醒吗？"])
    return "\n".join(lines), [product_public(p) for p in products]


# ---------- 工具实现：get_products（查询商品库） ----------


def _execute_tool(db: Session, tool_call) -> str:
    """执行模型请求的工具，返回 JSON 字符串（作为 tool 消息回填给模型）。"""
    import json

    name = tool_call.function.name
    try:
        args = json.loads(tool_call.function.arguments or "{}")
    except json.JSONDecodeError:
        args = {}

    if name == "get_products":
        query = db.query(Product)
        if args.get("category"):
            query = query.filter(Product.category == args["category"])
        limit = min(int(args.get("limit") or 3), 6)
        products = query.limit(limit).all()
        return json.dumps([product_public(p) for p in products], ensure_ascii=False)

    return json.dumps({"error": f"未知工具: {name}"}, ensure_ascii=False)


def _fallback_reply(message: str, db: Session):
    """降级逻辑：按意图关键词走对应的真实数据文案生成分支。"""
    if (
        "对比" in message
        or "比价" in message
        or any(k in message for k in _COMPARE_KEYS)
    ):
        return _fallback_compare(db)
    if any(k in message for k in _DISCOUNT_KEYS):
        return _fallback_discount(db)
    if any(k in message for k in _RECOMMEND_KEYS):
        return _fallback_recommend(db)
    return FALLBACK_DEFAULT, None


# ---------- 主流程 ----------


def run_chat(
    db: Session, user_message: str, history: list = None, stream: bool = False
):
    """执行一轮对话。

    参数：
        db: 数据库会话（工具查询用）。
        user_message: 用户本轮输入。
        history: 该会话的历史消息（不含 system），可为空列表。
        stream: True 时返回事件生成器；False 返回结果 dict。
    返回：
        stream=False -> {"content", "products", "messages", "llm_used", "tool_used"}
            - messages: 本轮应追加到记忆的 [user, assistant] 消息列表
            - products: 商品卡片列表（可能是 None）
            - llm_used: 是否真实调用了大模型
        stream=True  -> 生成器，逐块产出事件 dict：
            {"type": "delta", "content": ...}
            {"type": "products", "data": [...]}
            {"type": "done"}
            {"type": "error", "error": ...}
    """
    if stream:
        return _run_chat_stream(db, user_message, history or [])
    return _run_chat_once(db, user_message, history or [])


def _build_messages(user_message: str, history: list) -> list:
    """组装完整 messages：system + 历史 + 当前输入。"""
    messages = [
        {"role": "system", "content": render_system("shopping_assistant.system")}
    ]
    messages.extend(history)
    messages.append({"role": "user", "content": user_message})
    return messages


def _run_chat_once(db: Session, user_message: str, history: list) -> dict:
    """非流式：Function Calling 循环后返回完整结果。"""
    llm_used = False
    tool_used = False
    products = None
    messages = _build_messages(user_message, history)

    result = chat_glm(messages, tools=[get_tool("get_products")], max_tokens=512)

    # 降级：真实大模型不可用
    if result is None:
        content, products = _fallback_reply(user_message, db)
        return {
            "content": content,
            "products": products,
            "messages": [
                {"role": "user", "content": user_message},
                {"role": "assistant", "content": content},
            ],
            "llm_used": False,
            "tool_used": False,
        }

    llm_used = True

    # Function Calling 循环：模型请求工具 -> 执行 -> 回填 -> 再问
    for _ in range(MAX_TOOL_ROUNDS):
        tool_calls = result.get("tool_calls")
        if not tool_calls:
            break
        tool_used = True
        messages.append(
            {
                "role": "assistant",
                "content": result.get("content") or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in tool_calls
                ],
            }
        )
        for tc in tool_calls:
            tool_result = _execute_tool(db, tc)
            # 工具结果同时缓存在这里，用于给前端展示商品卡片
            if tc.function.name == "get_products":
                try:
                    import json as _json

                    parsed = _json.loads(tool_result)
                    if isinstance(parsed, list):
                        products = parsed
                except Exception:
                    pass
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": tool_result,
                }
            )
        result = chat_glm(messages, max_tokens=512)
        if result is None:  # 工具循环中调用失败，降级
            content, products = _fallback_reply(user_message, db)
            return {
                "content": content,
                "products": products,
                "messages": [
                    {"role": "user", "content": user_message},
                    {"role": "assistant", "content": content},
                ],
                "llm_used": False,
                "tool_used": tool_used,
            }

    content = result.get("content") or FALLBACK_DEFAULT

    return {
        "content": content,
        "products": products,
        "messages": [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": content},
        ],
        "llm_used": llm_used,
        "tool_used": tool_used,
    }


def _run_chat_stream(db: Session, user_message: str, history: list):
    """流式：先完成工具阶段（非流式），最终回答逐块产出。"""
    llm_used = False
    tool_used = False
    products = None
    messages = _build_messages(user_message, history)

    result = chat_glm(messages, tools=[get_tool("get_products")], max_tokens=512)

    if result is None:
        # 降级：把话术切成小块模拟打字机效果
        content, products = _fallback_reply(user_message, db)
        if products:
            yield {"type": "products", "data": products}
        for piece in _chunk_text(content):
            yield {"type": "delta", "content": piece}
        yield {"type": "done"}
        return

    llm_used = True

    # 工具阶段（非流式）
    for _ in range(MAX_TOOL_ROUNDS):
        tool_calls = result.get("tool_calls")
        if not tool_calls:
            break
        tool_used = True
        messages.append(
            {
                "role": "assistant",
                "content": result.get("content") or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in tool_calls
                ],
            }
        )
        for tc in tool_calls:
            tool_result = _execute_tool(db, tc)
            if tc.function.name == "get_products":
                try:
                    import json as _json

                    parsed = _json.loads(tool_result)
                    if isinstance(parsed, list):
                        products = parsed
                except Exception:
                    pass
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": tool_result,
                }
            )
        result = chat_glm(messages, max_tokens=512)
        if result is None:
            content, products = _fallback_reply(user_message, db)
            if products:
                yield {"type": "products", "data": products}
            for piece in _chunk_text(content):
                yield {"type": "delta", "content": piece}
            yield {"type": "done"}
            return

    # 最终回答：流式输出
    if products:
        yield {"type": "products", "data": products}

    full_content = ""
    gen = chat_glm(messages, max_tokens=512, stream=True)
    if gen is None:
        # 意外降级
        for piece in _chunk_text(FALLBACK_DEFAULT):
            yield {"type": "delta", "content": piece}
        yield {"type": "done"}
        return

    for chunk in gen:
        if "delta" in chunk:
            full_content += chunk["delta"]
            yield {"type": "delta", "content": chunk["delta"]}
        elif "error" in chunk:
            yield {"type": "error", "error": "模型输出中断，请重试"}

    # 流式结束后把本轮消息写回记忆（由路由层负责）
    yield {"type": "done"}


def _chunk_text(text: str, size: int = 4):
    """把文本切成小块（模拟流式输出）。"""
    for i in range(0, len(text), size):
        yield text[i : i + size]
