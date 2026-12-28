"""OpenAI 兼容路由 — 供 dsh-pet 桌面挂件直接接入大肥鱼后端，并同步对话到网页端"""
import json
import os
import re
import time
import uuid
from collections import deque
from typing import Any
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from ..schemas.chat import ChatMessage, ChatRequest
from .chat import chat as run_chat

router = APIRouter()

# 公网部署可选密钥：在 .env 中设置 OPENAI_COMPAT_KEY 后，请求必须带 Bearer Token
def _verify_key(authorization: str | None):
    expected = os.getenv("OPENAI_COMPAT_KEY", "").strip()
    if not expected:
        return
    token = ""
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if token != expected:
        raise HTTPException(status_code=401, detail="Invalid API Key")

# 挂件对话同步池（供前端 GET /api/pet/chat-history 轮询展示）
PET_SYNC_MESSAGES: deque[dict[str, Any]] = deque(maxlen=100)


def _strip_pet_user_prompt(text: str) -> str:
    """去掉 dsh-pet 自动拼接在用户消息后面的 [配图] / [动作] 指令"""
    cleaned = re.split(r"\s*(?:\[配图\]|\[动作\])", text, maxsplit=1)[0]
    return cleaned.strip()


def _strip_pet_reply_tags(text: str) -> str:
    """去掉回复末尾给 dsh-pet 消费的 [图:...] / [动作:...] 标记"""
    cleaned = re.sub(r"\s*\[(?:图|动作):[^\]]+\]", "", text)
    return cleaned.strip()


def _is_auto_whisper(text: str) -> bool:
    """判断是否为 dsh-pet 定时自动触发的日常碎碎念（不同步到网页聊天记录）"""
    return "日常碎碎念" in text or text.startswith("随便说一句")


def _extract_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
            elif isinstance(item, str):
                parts.append(item)
        return "".join(parts)
    return str(content or "")


class OpenAIChatReq(BaseModel):
    model: str = "dafeiyu"
    messages: list[dict[str, Any]]
    stream: bool = False
    max_tokens: int | None = 500
    temperature: float | None = 0.7


@router.get("/models")
async def list_models(authorization: str | None = Header(default=None)):
    _verify_key(authorization)
    return {
        "object": "list",
        "data": [
            {
                "id": "dafeiyu",
                "object": "model",
                "created": int(time.time()),
                "owned_by": "dafeiyu",
            }
        ],
    }


@router.post("/chat/completions")
async def chat_completions(req: OpenAIChatReq, authorization: str | None = Header(default=None)):
    _verify_key(authorization)
    # 过滤掉外部客户端自带的 system prompt，保留 user/assistant 对话上下文
    clean_msgs: list[ChatMessage] = []
    last_user_text = ""
    for m in req.messages:
        role = m.get("role", "")
        text = _extract_text(m.get("content", "")).strip()
        if not text:
            continue
        if role in ("user", "assistant"):
            clean_msgs.append(ChatMessage(role=role, content=text))
            if role == "user":
                last_user_text = text

    if not clean_msgs:
        clean_msgs.append(ChatMessage(role="user", content="你好"))
        last_user_text = "你好"

    # 复用大肥鱼核心对话逻辑（含豆包 + 控灯 + 查天气 + 查时间）
    out = await run_chat(
        ChatRequest(
            messages=clean_msgs,
            stream=False,
            max_tokens=req.max_tokens or 500,
            temperature=req.temperature if req.temperature is not None else 0.7,
        )
    )
    reply_text = out.content or (f"出错了：{out.error}" if out.error else "大肥鱼暂时没听清，再说一次吧~")

    # 记录到同步池，网页对话框轮询后会立刻显示（过滤自动碎碎念，并清洗 dsh-pet 附加指令）
    if last_user_text and not _is_auto_whisper(last_user_text):
        display_user = _strip_pet_user_prompt(last_user_text)
        display_reply = _strip_pet_reply_tags(reply_text)
        now_ms = int(time.time() * 1000)
        if display_user:
            PET_SYNC_MESSAGES.append({
                "role": "user",
                "content": display_user,
                "ts": now_ms,
            })
        if display_reply:
            PET_SYNC_MESSAGES.append({
                "role": "assistant",
                "content": display_reply,
                "ts": now_ms + 1,
            })

    completion_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
    created = int(time.time())

    if req.stream:
        async def _sse():
            chunk = {
                "id": completion_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": req.model,
                "choices": [
                    {
                        "index": 0,
                        "delta": {"role": "assistant", "content": reply_text},
                        "finish_reason": None,
                    }
                ],
            }
            yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
            end_chunk = {
                "id": completion_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": req.model,
                "choices": [
                    {
                        "index": 0,
                        "delta": {},
                        "finish_reason": "stop",
                    }
                ],
            }
            yield f"data: {json.dumps(end_chunk, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(_sse(), media_type="text/event-stream")

    return {
        "id": completion_id,
        "object": "chat.completion",
        "created": created,
        "model": req.model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": reply_text},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }
