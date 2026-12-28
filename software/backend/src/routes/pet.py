"""桌宠联动路由 — 管理 dsh-pet 桌面独立悬浮窗启动与动作联动"""
import asyncio
import os
import logging
import subprocess
from pathlib import Path
import httpx
from fastapi import APIRouter
from pydantic import BaseModel

logger = logging.getLogger(__name__)
router = APIRouter()

# dsh-pet 独立模式默认监听地址（可通过环境变量 DSH_PET_URL 覆盖）
DSH_PET_BASE = os.getenv("DSH_PET_URL", "http://127.0.0.1:3080/dsh-pet-7340")
_parents = Path(__file__).resolve().parents
_PET_DIR = (_parents[4] if len(_parents) > 4 else _parents[-1]) / "dsh-pet" / "dsh-pet"
_pet_proc: subprocess.Popen | None = None
_active_lock_id: str | None = None
_release_task: asyncio.Task | None = None

# 聊天动作/表情名 -> dsh-pet 动画名（不带 .webm 后缀）
ACTION_MAP: dict[str, str] = {
    "doze": "原地小憩沉眠",
    "hair_back2": "凭空生花",
    "milk_tea": "吃白饭",
    "phone": "原地专心玩魔方",
    "star": "可爱宅舞",
    "cry": "余额-分文不剩",
    "angry": "侧身急躁跑",
    "coat": "东张西望",
    "black_face": "偷吃零食被抓住",
    "black_hair": "优雅女仆舞",
}

# 灯光状态 -> dsh-pet 动画名
LIGHT_MAP: dict[str, str] = {
    "red": "放孔明灯",
    "yellow": "讨糖南瓜灯",
    "green": "蝴蝶蜜蜂环绕头顶开花",
    "off": "原地小憩沉眠",
}


def start_desktop_pet():
    """随后端启动自动拉起 dsh-pet 独立悬浮窗进程"""
    global _pet_proc
    if _pet_proc is not None and _pet_proc.poll() is None:
        return
    standalone_js = _PET_DIR / "lib" / "standalone.js"
    if not standalone_js.is_file():
        logger.warning(f"[pet] 未找到 {standalone_js}，跳过自动启动桌面悬浮窗")
        return
    try:
        _pet_proc = subprocess.Popen(
            ["node", str(standalone_js)],
            cwd=str(_PET_DIR),
        )
        logger.info(f"[pet] 已随后端自动启动 dsh-pet 独立悬浮窗 (PID={_pet_proc.pid})")
    except Exception as e:
        logger.warning(f"[pet] 启动 dsh-pet 失败: {e}")


def stop_desktop_pet():
    """随后端关闭自动退出 dsh-pet 独立悬浮窗进程"""
    global _pet_proc
    if _pet_proc is not None and _pet_proc.poll() is None:
        logger.info(f"[pet] 正在关闭 dsh-pet 独立悬浮窗 (PID={_pet_proc.pid})")
        _pet_proc.terminate()
        try:
            _pet_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _pet_proc.kill()
    _pet_proc = None


class WebStatusReq(BaseModel):
    active: bool


async def _set_desktop_pet_visible(visible: bool) -> bool:
    """控制 dsh-pet 独立悬浮窗显示/隐藏。
    网页打开时隐藏桌面悬浮窗（none），网页关闭时显示桌面悬浮窗（desktop）。
    """
    display = "desktop" if visible else "none"
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.post(
                f"{DSH_PET_BASE}/pet-display",
                json={"petId": "main", "display": display},
            )
            return resp.status_code < 400
    except Exception as e:
        logger.debug(f"[pet] dsh-pet 未运行或不可达: {e}")
        return False


@router.post("/pet/web-status")
async def report_web_status(req: WebStatusReq):
    """前端打开时上报 active=true（隐藏桌面悬浮窗），关闭时上报 active=false（显示桌面悬浮窗）"""
    ok = await _set_desktop_pet_visible(not req.active)
    return {"status": "success", "web_active": req.active, "desktop_synced": ok}


class PetActionReq(BaseModel):
    action: str | None = None
    light: str | None = None
    name: str | None = None


async def _release_lock_later(lock_id: str, delay: float = 6.0):
    global _active_lock_id
    try:
        await asyncio.sleep(delay)
        async with httpx.AsyncClient(timeout=2.0) as client:
            await client.post(
                f"{DSH_PET_BASE}/lock/release",
                params={"pet": "main", "lock": lock_id},
            )
    except asyncio.CancelledError:
        return
    except Exception as e:
        logger.debug(f"[pet] 释放锁失败: {e}")
    finally:
        if _active_lock_id == lock_id:
            _active_lock_id = None


async def _acquire_lock(client: httpx.AsyncClient) -> str | None:
    """获取或续期 dsh-pet 占用锁"""
    global _active_lock_id
    lock_id = _active_lock_id
    if lock_id:
        renew = await client.post(
            f"{DSH_PET_BASE}/lock",
            params={"pet": "main"},
            json={"lockId": lock_id},
        )
        if renew.status_code >= 400 or not renew.json().get("ok", True):
            lock_id = None

    if not lock_id:
        lock_resp = await client.post(
            f"{DSH_PET_BASE}/lock",
            params={"pet": "main"},
            json={},
        )
        lock_data = lock_resp.json()
        lock_id = lock_data.get("lockId")
        if not lock_id:
            logger.debug(f"[pet] 取锁失败: {lock_data}")
            return None

    _active_lock_id = lock_id
    return lock_id


def _schedule_lock_release(lock_id: str, delay: float = 6.0):
    global _release_task
    if _release_task and not _release_task.done():
        _release_task.cancel()
    _release_task = asyncio.create_task(_release_lock_later(lock_id, delay))


async def _play_desktop_pet_anim(anim_name: str) -> bool:
    """通过 dsh-pet 占用锁 + 点播接口驱动桌面挂件播放指定动画"""
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            lock_id = await _acquire_lock(client)
            if not lock_id:
                return False

            anim_resp = await client.post(
                f"{DSH_PET_BASE}/anim",
                params={"pet": "main", "lock": lock_id},
                json={"name": anim_name},
            )
            ok = anim_resp.status_code < 400 and anim_resp.json().get("ok", True)
            _schedule_lock_release(lock_id)
            return ok
    except Exception as e:
        logger.debug(f"[pet] 触发桌面挂件动画失败: {e}")
        return False


async def _broadcast_desktop_pet(text: str, duration: int | None = None, anim: bool = False) -> bool:
    """将网页对话框的大肥鱼回复同步显示到桌面挂件头顶气泡"""
    clean = text.strip()
    if not clean:
        return False
    if duration is None:
        duration = max(8000, min(20000, len(clean) * 200))
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            lock_id = await _acquire_lock(client)
            if not lock_id:
                return False

            resp = await client.post(
                f"{DSH_PET_BASE}/broadcast",
                params={"pet": "main", "lock": lock_id},
                json={"text": clean, "duration": duration, "anim": anim},
            )
            ok = resp.status_code < 400 and resp.json().get("ok", True)
            _schedule_lock_release(lock_id)
            return ok
    except Exception as e:
        logger.debug(f"[pet] 同步桌面挂件气泡失败: {e}")
        return False


class PetSayReq(BaseModel):
    text: str
    duration: int | None = None
    anim: bool = False


@router.post("/pet/say")
async def trigger_pet_say(req: PetSayReq):
    """前端对话框收到 AI 回复后，同步弹出到桌面挂件头顶气泡"""
    ok = await _broadcast_desktop_pet(req.text, req.duration, req.anim)
    return {"status": "success", "synced": ok}


@router.get("/pet/chat-history")
async def get_pet_chat_history(rounds: int = 10):
    """读取桌面挂件经由 /v1/chat/completions 产生的对话记录，供网页端实时同步显示"""
    from .openai_compat import PET_SYNC_MESSAGES

    limit = max(0, rounds * 2)
    msgs = list(PET_SYNC_MESSAGES)[-limit:] if limit else []
    return {"ok": True, "messages": msgs}


@router.post("/pet/action")
async def trigger_pet_action(req: PetActionReq):
    """前端聊天表情/动作或灯光切换时，驱动桌面挂件播放对应动画"""
    anim_name = req.name
    if not anim_name and req.light:
        anim_name = LIGHT_MAP.get(req.light)
    if not anim_name and req.action and req.action != "idle":
        anim_name = ACTION_MAP.get(req.action)

    if not anim_name:
        return {"status": "ignored", "played": False}

    ok = await _play_desktop_pet_anim(anim_name)
    return {"status": "success", "anim": anim_name, "played": ok}
