"""轻量级长期记忆模块（JSON 持久化 + TTL 定期自动清理，零额外依赖）"""
import asyncio
import json
import logging
import os
import time
import uuid
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
_MEMORY_FILE = _DATA_DIR / "memory.json"

DEFAULT_TTL_DAYS = float(os.getenv("MEMORY_TTL_DAYS", "7"))
MAX_MEMORY_ITEMS = int(os.getenv("MEMORY_MAX_ITEMS", "50"))
CLEANUP_INTERVAL_SEC = 6 * 3600  # 每 6 小时定期清理一次

_cleanup_task: asyncio.Task | None = None


def _load_raw() -> list[dict[str, Any]]:
    if not _MEMORY_FILE.is_file():
        return []
    try:
        data = json.loads(_MEMORY_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception as e:
        logger.warning(f"[memory] 读取失败: {e}")
        return []


def _save_raw(items: list[dict[str, Any]]) -> None:
    try:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        _MEMORY_FILE.write_text(
            json.dumps(items, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception as e:
        logger.warning(f"[memory] 写入失败: {e}")


def cleanup_expired() -> int:
    """清理已过期的记忆条目，返回删除数量"""
    now = time.time()
    items = _load_raw()
    kept = [m for m in items if float(m.get("expires_at", 0)) > now]
    removed = len(items) - len(kept)
    if removed > 0:
        _save_raw(kept)
        logger.info(f"[memory] 已自动清理 {removed} 条过期记忆")
    return removed


def add_memory(content: str, ttl_days: float | None = None) -> dict[str, Any]:
    """保存一条短期/长期记忆（默认保留 7 天，自动去重与限额淘汰）"""
    text = content.strip()
    now = time.time()
    days = ttl_days if (ttl_days and ttl_days > 0) else DEFAULT_TTL_DAYS
    days = min(days, 30.0)  # 单条最多保留 30 天

    items = [m for m in _load_raw() if float(m.get("expires_at", 0)) > now]
    # 相同内容刷新过期时间，不重复堆积
    items = [m for m in items if m.get("content") != text]

    entry = {
        "id": uuid.uuid4().hex[:8],
        "content": text,
        "created_at": now,
        "expires_at": now + days * 86400,
    }
    items.append(entry)

    if len(items) > MAX_MEMORY_ITEMS:
        items = items[-MAX_MEMORY_ITEMS:]

    _save_raw(items)
    return entry


def get_active_memories() -> list[dict[str, Any]]:
    """获取所有未过期的记忆"""
    now = time.time()
    items = _load_raw()
    kept = [m for m in items if float(m.get("expires_at", 0)) > now]
    if len(kept) != len(items):
        _save_raw(kept)
    return kept


def format_memories_for_prompt() -> str:
    """格式化为注入 SYSTEM_PROMPT 的记忆片段"""
    items = get_active_memories()
    if not items:
        return ""
    lines = "\n".join(f"- {m['content']}" for m in items[-20:])
    return f"\n\n【已记住的用户信息（自动定期过期）】\n{lines}"


async def _periodic_cleanup_loop():
    while True:
        try:
            cleanup_expired()
        except Exception as e:
            logger.warning(f"[memory] 定期清理异常: {e}")
        await asyncio.sleep(CLEANUP_INTERVAL_SEC)


async def start_memory_cleanup():
    """随 FastAPI 启动定期清理后台任务"""
    global _cleanup_task
    cleanup_expired()
    if _cleanup_task is None or _cleanup_task.done():
        _cleanup_task = asyncio.create_task(_periodic_cleanup_loop())


async def stop_memory_cleanup():
    global _cleanup_task
    if _cleanup_task and not _cleanup_task.done():
        _cleanup_task.cancel()
        _cleanup_task = None
