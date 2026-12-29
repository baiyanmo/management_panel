"""摄像头视频流与抓拍路由（接收 ESP32-S3-CAM 推送的 JPEG 帧，转发给网页端）"""
import asyncio
import time
from typing import AsyncGenerator

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse

router = APIRouter(prefix="/camera", tags=["camera"])

_MAX_FRAME_BYTES = 512 * 1024  # 单帧上限 512KB
_ONLINE_TIMEOUT_SEC = 10.0     # 10 秒无新帧视为离线

_latest_frame: bytes = b""
_latest_ts: float = 0.0
_frame_seq: int = 0
_frame_event: asyncio.Event | None = None


def _get_event() -> asyncio.Event:
    global _frame_event
    if _frame_event is None:
        _frame_event = asyncio.Event()
    return _frame_event


def get_latest_frame() -> tuple[bytes, float]:
    """供后端其他模块（如 AI 视觉识图）直接获取最新一帧 JPEG"""
    return _latest_frame, _latest_ts


@router.post("/frame")
async def upload_frame(request: Request):
    """接收 ESP32-S3-CAM 推送的单帧 JPEG（Content-Type: image/jpeg）"""
    global _latest_frame, _latest_ts, _frame_seq
    data = await request.body()
    if not data:
        return JSONResponse(status_code=400, content={"ok": False, "detail": "empty frame"})
    if len(data) > _MAX_FRAME_BYTES:
        return JSONResponse(status_code=413, content={"ok": False, "detail": "frame too large"})

    _latest_frame = data
    _latest_ts = time.time()
    _frame_seq += 1

    ev = _get_event()
    ev.set()
    ev.clear()
    return {"ok": True, "size": len(data), "seq": _frame_seq}


@router.get("/status")
async def camera_status():
    """查询摄像头在线状态与最新帧信息"""
    now = time.time()
    age = round(now - _latest_ts, 2) if _latest_ts > 0 else None
    online = bool(_latest_frame) and age is not None and age <= _ONLINE_TIMEOUT_SEC
    return {
        "ok": True,
        "online": online,
        "age_sec": age,
        "size": len(_latest_frame),
        "seq": _frame_seq,
    }


@router.get("/snapshot")
async def camera_snapshot():
    """获取最新一帧 JPEG 抓拍"""
    if not _latest_frame:
        return JSONResponse(status_code=404, content={"ok": False, "detail": "暂无摄像头画面"})
    return Response(
        content=_latest_frame,
        media_type="image/jpeg",
        headers={"Cache-Control": "no-store"},
    )


async def _mjpeg_generator(request: Request) -> AsyncGenerator[bytes, None]:
    last_seq = -1
    while True:
        if await request.is_disconnected():
            break

        if _latest_frame and _frame_seq != last_seq:
            frame = _latest_frame
            last_seq = _frame_seq
            header = (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n"
                b"Content-Length: " + str(len(frame)).encode("ascii") + b"\r\n\r\n"
            )
            yield header + frame + b"\r\n"
            continue

        ev = _get_event()
        try:
            await asyncio.wait_for(ev.wait(), timeout=5.0)
        except asyncio.TimeoutError:
            # 定时检查客户端是否已断开
            continue


@router.get("/stream")
async def camera_stream(request: Request):
    """输出标准 MJPEG 实时视频流（供网页 <img> 标签直接播放）"""
    return StreamingResponse(
        _mjpeg_generator(request),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "X-Accel-Buffering": "no",  # 禁用 Nginx 缓冲，降低实时流延迟
        },
    )
