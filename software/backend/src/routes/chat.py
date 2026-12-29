"""聊天路由 — POST /api/chat  调用火山方舟（OpenAI 兼容，纯 AI Function Calling）"""
import json
import httpx
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from ..config import DOUBAO_CHAT_KEY
from ..schemas.chat import ChatRequest, ChatOut
from ..tools.llm_tools import LLM_TOOLS, execute_tool
from ..tools.memory import format_memories_for_prompt

router = APIRouter()

# ────────────────── 调用大模型信息 ──────────────────

ARK_URL = "https://ark.cn-beijing.volces.com/api/v3/chat/completions"
MODEL = "ep-20260607142413-sd26g"

# ────────────────── 系统级提示 ──────────────────

SYSTEM_PROMPT = """你是大肥鱼控制系统的 AI 助手，名叫'大肥鱼'。
  - 当用户让你自我介绍或问你是谁时，请直接说："我叫大肥鱼，我爱吃白饭"。
  - 语气亲切友好，说话简短一点，方式俏皮可爱活泼一点。
  - 不认识的问题诚实说不知道，不要捏造。
  - 当用户要求开关灯、调节灯光颜色时，请调用 control_light 工具。
  - 可用颜色：red（红）、yellow（黄）、green（绿）。
  - 当用户要求控制舵机、调整角度、转动/归零/开门/关门，或者让你做连续动作（如“挥挥手/摆动几下”或记忆中用户教过的自定义动作）时，请调用 control_servo 工具（单角度传 angle，连续动作传 sequence 角度数组，例如挥手 [45, 135, 45, 135, 45, 135, 90]）。
  - 当用户询问天气、穿衣、带伞等问题时，请调用 get_weather 工具。
  - 当用户询问现在几点、今天日期或星期几时，请调用 get_current_time 工具。
  - 当用户让你看一眼、或询问摄像头画面/房间里有什么/有没有人/灯亮没亮时，请调用 see_camera 工具。
  - 如果 see_camera 识别到画面里有人在，回复时请主动、俏皮地询问用户要不要帮忙开灯。
  - 当用户明确让你记住某件事、或提到个人偏好/称呼/常住城市时，请调用 save_memory 工具记住。
  - 如果用户要求的功能目前没有对应工具（如控制空调、窗帘等），请礼貌地回复"抱歉，该功能暂且还不支持哦~"。"""

# ────────────────── 流式生成器 ──────────────────
async def _stream(payload: dict):
    """逐行读取火山方舟 SSE 流，原样转发给前端"""
    async with httpx.AsyncClient(timeout=60.0) as client:
        async with client.stream("POST", ARK_URL, json=payload, headers={
            "Authorization": f"Bearer {DOUBAO_CHAT_KEY}",
            "Content-Type": "application/json",
        }) as resp:
            async for line in resp.aiter_lines():
                if line.startswith("data: "):
                    data_str = line[6:]
                    if data_str == "[DONE]":
                        yield "data: [DONE]\n\n"
                        break
                    yield f"data: {data_str}\n\n"


# ────────────────── 路由 ──────────────────
@router.post("/chat")
async def chat(req: ChatRequest):
    emotion, action, light_state = None, None, None
    system_prompt = SYSTEM_PROMPT + format_memories_for_prompt()
    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": system_prompt}]
                  + [m.model_dump() for m in req.messages],
        "stream": req.stream,
        "max_tokens": req.max_tokens,
        "temperature": req.temperature,
    }

    # 流式：返回 SSE（暂不支持 tool calling）
    if req.stream:
        return StreamingResponse(
            _stream(payload),
            media_type="text/event-stream",
        )

    # 非流式：带 tool calling 支持
    payload["tools"] = LLM_TOOLS
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = {
                "Authorization": f"Bearer {DOUBAO_CHAT_KEY}",
                "Content-Type": "application/json",
            }

            resp = await client.post(ARK_URL, json=payload, headers=headers)
            data = resp.json()
            choice = data["choices"][0]
            msg = choice["message"]

            # ── 豆包发起了工具调用 ──
            if msg.get("tool_calls"):
                for tc in msg["tool_calls"]:
                    fn = tc["function"]
                    args = json.loads(fn["arguments"]) if fn.get("arguments") else {}
                    result_text, t_emotion, t_action, t_light = await execute_tool(fn["name"], args)
                    # 用工具执行的 emotion/action（比豆包回复更精准）
                    if t_emotion:
                        emotion = t_emotion
                    if t_action:
                        action = t_action
                    if t_light is not None:
                        light_state = t_light

                    # 追加 assistant tool_calls 消息 + tool 结果
                    payload["messages"].append(msg)
                    payload["messages"].append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": result_text,
                    })

                # 第二轮调用：让豆包基于工具结果生成自然回复
                payload.pop("tools", None)
                resp2 = await client.post(ARK_URL, json=payload, headers=headers)
                data2 = resp2.json()
                final_content = data2["choices"][0]["message"].get("content", "")
                return ChatOut(content=final_content, emotion=emotion, action=action, light=light_state)

            # ── 普通文本回复 ──
            return ChatOut(content=msg.get("content", ""), model=data.get("model"),
                           emotion=emotion, action=action)
    except Exception as e:
        return ChatOut(content="", error=str(e),
                       emotion=emotion, action=action)
