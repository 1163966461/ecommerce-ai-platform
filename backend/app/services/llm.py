"""大模型服务封装：智谱 GLM（OpenAI 兼容接口）。

能力：
1. 优雅降级：未配置 API Key 或调用失败时返回 None，由路由层回退到内置模拟逻辑。
2. 指数退避重试：限流(429)/网络抖动/超时/5xx 自动重试（鉴权错误不重试）。
3. 调用观测：记录次数、token 用量、耗时、错误数，可通过 get_llm_stats() 查看，
   配合 GET /api/llm/stats 接口做成本监控教学演示。
4. 高级能力透传：tools（Function Calling）、response_format（严格 JSON）、
   stream（流式输出）。

用法示例：
    from app.services.llm import chat_glm
    result = chat_glm([...])          # -> {"content", "tool_calls", "usage", "latency_ms"} 或 None
    for chunk in chat_glm([...], stream=True):   # 流式 -> 逐块 {"delta"} / {"done"} / {"error"}
        ...
"""
import time

from app.config import settings

# ---------- 全局调用统计（教学演示用；生产可用 Prometheus/日志替代） ----------
_STATS = {
    "calls": 0,               # 成功调用次数
    "errors": 0,              # 失败次数
    "retries": 0,             # 重试次数
    "prompt_tokens": 0,       # 输入 token 累计
    "completion_tokens": 0,   # 输出 token 累计
    "total_tokens": 0,        # 总 token 累计
    "last_latency_ms": 0,     # 最近一次耗时
    "total_latency_ms": 0,    # 累计耗时
}


def get_llm_stats() -> dict:
    """返回累计调用统计（供 /api/llm/stats 接口展示）。"""
    return {
        **_STATS,
        "avg_latency_ms": round(_STATS["total_latency_ms"] / max(_STATS["calls"], 1)),
    }


def reset_llm_stats() -> None:
    """清空统计（一般仅在测试中使用）。"""
    _STATS.update({k: 0 for k in _STATS})


def is_llm_enabled() -> bool:
    """是否配置了 API Key（开启真实大模型调用）。"""
    return bool((settings.ZHIPU_API_KEY or "").strip())


def _new_client():
    """创建 OpenAI 客户端（延迟 import，避免未安装 openai 时影响其他功能）。"""
    from openai import OpenAI

    return OpenAI(
        api_key=settings.ZHIPU_API_KEY,
        base_url=settings.LLM_BASE_URL,
        timeout=settings.LLM_TIMEOUT,
    )


def _is_retryable(exc: Exception) -> bool:
    """是否值得重试：限流 / 网络 / 超时 / 5xx。鉴权(401)与参数错误(400)不重试。"""
    name = type(exc).__name__.lower()
    if any(k in name for k in ("authentication", "permission", "badrequest", "invalid", "notfound")):
        return False
    return True


def _record_usage(usage) -> None:
    """累计 token 用量。"""
    if not usage:
        return
    _STATS["prompt_tokens"] += usage.prompt_tokens or 0
    _STATS["completion_tokens"] += usage.completion_tokens or 0
    _STATS["total_tokens"] += usage.total_tokens or 0


def chat_glm(
    messages: list,
    temperature: float = 0.7,
    max_tokens: int = 1024,
    tools: list = None,
    response_format: dict = None,
    stream: bool = False,
    retries: int = 2,
):
    """调用智谱 GLM 对话接口。

    参数：
        messages: OpenAI 风格消息列表。
        tools: Function Calling 工具定义列表（可选）。
        response_format: 如 {"type": "json_object"}（可选）。
        stream: True 时返回逐块生成器；False 返回完整结果 dict。
    返回：
        stream=False -> {"content", "tool_calls", "usage", "latency_ms"} 或 None（降级）
        stream=True  -> 生成器，逐块产出 {"delta": str}，结束产出 {"done": True, "full_content"}，
                        失败产出 {"error": str}；未配置 Key 时返回 None
    """
    if not is_llm_enabled():
        return None

    kwargs = dict(
        model=settings.LLM_MODEL,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
        stream=stream,
    )
    if tools:
        kwargs["tools"] = tools
    if response_format:
        kwargs["response_format"] = response_format

    client = _new_client()

    # ---- 流式模式：不做自动重试（生成器中途失败由调用方兜底），直接返回生成器 ----
    if stream:
        return _stream_gen(client, kwargs)

    # ---- 非流式模式：指数退避重试 ----
    attempt = 0
    while True:
        try:
            t0 = time.time()
            resp = client.chat.completions.create(**kwargs)
            latency = int((time.time() - t0) * 1000)
            _STATS["calls"] += 1
            _STATS["last_latency_ms"] = latency
            _STATS["total_latency_ms"] += latency
            _record_usage(resp.usage)

            choice = resp.choices[0] if resp.choices else None
            usage = resp.usage
            return {
                "content": (choice.message.content or "").strip() if choice else None,
                "tool_calls": choice.message.tool_calls if choice else None,
                "usage": {
                    "prompt_tokens": usage.prompt_tokens if usage else 0,
                    "completion_tokens": usage.completion_tokens if usage else 0,
                    "total_tokens": usage.total_tokens if usage else 0,
                },
                "latency_ms": latency,
            }
        except Exception as e:
            _STATS["errors"] += 1
            if attempt < retries and _is_retryable(e):
                _STATS["retries"] += 1
                attempt += 1
                time.sleep(min(2 ** attempt, 4))  # 指数退避：2s, 4s
                print(f"[llm] 调用失败({type(e).__name__})，第 {attempt} 次重试: {e}")
                continue
            print(f"[llm] GLM 调用失败，降级为内置模拟: {type(e).__name__}: {e}")
            return None


def _stream_gen(client, kwargs):
    """执行流式调用：逐块产出 {"delta"}，结束产出 {"done", "full_content"}，失败产出 {"error"}。"""
    t0 = time.time()
    try:
        stream_resp = client.chat.completions.create(**kwargs)
        full = []
        for chunk in stream_resp:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            piece = delta.content or ""
            if piece:
                full.append(piece)
                yield {"delta": piece}
        # 流式统计：usage 在最后一个 chunk
        _STATS["calls"] += 1
        _STATS["last_latency_ms"] = int((time.time() - t0) * 1000)
        _STATS["total_latency_ms"] += _STATS["last_latency_ms"]
        _record_usage(getattr(stream_resp, "usage", None))
        yield {"done": True, "full_content": "".join(full)}
    except Exception as e:
        _STATS["errors"] += 1
        print(f"[llm] 流式调用失败: {type(e).__name__}: {e}")
        yield {"error": str(e)}
