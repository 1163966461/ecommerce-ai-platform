"""会话记忆服务：为 AI 购物助手提供多轮对话上下文。

实现：进程内内存字典（教学演示用）。
生产环境应替换为 Redis（带过期时间）或数据库持久化。

约定：
- session_id 由前端生成并随每次请求传入，形如 "sess-xxx"。
- 每条会话只保存「用户 + 助手」消息对，system 提示词由调用方注入。
- 历史长度有上限（MAX_HISTORY），超出时从最旧开始截断——
  这是「上下文窗口」有限这一现实的经典应对手段。
"""
import threading
import time

MAX_SESSIONS = 200        # 最多缓存的会话数（超出淘汰最旧）
MAX_HISTORY = 10          # 每会话最多保留的消息条数（超过截断最旧）

_sessions: dict = {}      # session_id -> {"messages": [...], "updated": 时间戳}
_lock = threading.Lock()


def get_history(session_id: str) -> list:
    """取某会话的历史消息列表（不含 system），无则返回空列表。"""
    with _lock:
        sess = _sessions.get(session_id)
        return list(sess["messages"]) if sess else []


def append_message(session_id: str, role: str, content: str) -> None:
    """向会话追加一条消息，并做容量控制（淘汰最旧会话、截断历史）。"""
    with _lock:
        now = time.time()
        sess = _sessions.get(session_id)
        if sess is None:
            # 容量控制：会话数超限时删除最旧的
            if len(_sessions) >= MAX_SESSIONS:
                oldest = min(_sessions.items(), key=lambda kv: kv[1]["updated"])[0]
                del _sessions[oldest]
            sess = {"messages": [], "updated": now}
            _sessions[session_id] = sess
        sess["messages"].append({"role": role, "content": content})
        # 历史截断：只保留最近 MAX_HISTORY 条
        if len(sess["messages"]) > MAX_HISTORY:
            sess["messages"] = sess["messages"][-MAX_HISTORY:]
        sess["updated"] = now


def clear_session(session_id: str) -> None:
    """清空会话（可暴露为「新会话」接口）。"""
    with _lock:
        _sessions.pop(session_id, None)


def session_count() -> int:
    """当前缓存的会话数（教学/监控用）。"""
    with _lock:
        return len(_sessions)
