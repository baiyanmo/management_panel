"""豆包 Function Calling 工具定义 — 供大模型调用的外部能力"""
import asyncio
import base64
import logging
import os
import time
import httpx
from ..config import DOUBAO_CHAT_KEY
from .mqtt_light import send_shared_attributes, is_device_online
from .actions import Live2DActions
from .weather import fetch_weather
from .time import now
from .memory import add_memory

logger = logging.getLogger(__name__)

ARK_URL = "https://ark.cn-beijing.volces.com/api/v3/chat/completions"
DEFAULT_VISION_MODEL = "ep-20260607142413-sd26g"

# ────────────────── 工具 Schema（OpenAI function calling 格式） ──────────────────

LIGHT_TOOL = {
    "type": "function",
    "function": {
        "name": "control_light",
        "description": "控制房间的氛围灯。可以开灯、关灯，或切换灯的颜色（红/黄/绿）。",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["on", "off"],
                    "description": "开灯或关灯",
                },
                "color": {
                    "type": "string",
                    "enum": ["red", "yellow", "green"],
                    "description": "灯的颜色，开灯时指定，默认红色",
                },
            },
            "required": ["action"],
        },
    },
}

WEATHER_TOOL = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "查询指定城市的实时天气（温度、天气状况、湿度、风力）。默认城市为邯郸。",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "城市名称，例如：邯郸、北京、上海。用户未指定时默认邯郸。",
                },
            },
            "required": [],
        },
    },
}

TIME_TOOL = {
    "type": "function",
    "function": {
        "name": "get_current_time",
        "description": "获取当前的日期、星期和具体时间。",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
}

CAMERA_TOOL = {
    "type": "function",
    "function": {
        "name": "see_camera",
        "description": "通过 ESP32-S3-CAM 摄像头查看当前实时画面并识别内容。当用户让你看一眼、或询问房间里有什么、有没有人、灯亮没亮、桌子上有什么时调用。",
        "parameters": {
            "type": "object",
            "properties": {
                "question": {
                    "type": "string",
                    "description": "需要重点观察的问题，例如：房间里有人吗、灯亮着吗、桌上有什么。",
                },
            },
            "required": [],
        },
    },
}

MEMORY_TOOL = {
    "type": "function",
    "function": {
        "name": "save_memory",
        "description": "记住用户的偏好、称呼、常住城市或重要事项（默认保存 7 天后自动过期删除）。当用户说“记住我喜欢...”“以后叫我...”或透露长期偏好时调用。",
        "parameters": {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": "需要记住的简短事实，例如：用户喜欢开黄灯、用户常住邯郸。",
                },
                "ttl_days": {
                    "type": "number",
                    "description": "保留天数，默认 7 天，最多 30 天。",
                },
            },
            "required": ["content"],
        },
    },
}

SERVO_TOOL = {
    "type": "function",
    "function": {
        "name": "control_servo",
        "description": "控制 STM32 上的舵机：可以转到单个角度（angle），或者按角度序列依次连续转动（sequence，例如挥手 [45, 135, 45, 135, 90] 或记忆里用户教过的自定义动作）。",
        "parameters": {
            "type": "object",
            "properties": {
                "angle": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 180,
                    "description": "单次目标角度（0~180 的整数）",
                },
                "sequence": {
                    "type": "array",
                    "items": {"type": "integer", "minimum": 0, "maximum": 180},
                    "description": "连续动作的角度序列（最多 12 步），例如挥手 [45, 135, 45, 135, 45, 135, 90]。",
                },
                "interval": {
                    "type": "number",
                    "description": "序列每步之间的间隔秒数，默认 0.45 秒（范围 0.2~2.0）。",
                },
            },
            "required": [],
        },
    },
}

LLM_TOOLS = [LIGHT_TOOL, WEATHER_TOOL, TIME_TOOL, CAMERA_TOOL, MEMORY_TOOL, SERVO_TOOL]


# ────────────────── 工具实现 ──────────────────

async def control_servo(
    angle: int | None = None,
    sequence: list[int] | None = None,
    interval: float = 0.45,
) -> tuple[str, str | None, str | None, str | None]:
    """控制 STM32 舵机：支持单角度或自定义角度序列（可由大模型结合记忆动态编排）。"""
    if not is_device_online():
        emotion, action_name = Live2DActions.black_face()
        return ("设备当前离线，无法控制舵机，请检查 ESP32 是否已通电联网。", emotion, action_name, None)

    if sequence and isinstance(sequence, list):
        steps: list[int] = []
        for item in sequence[:12]:
            try:
                steps.append(max(0, min(180, int(item))))
            except (TypeError, ValueError):
                continue
        if not steps:
            return ("角度序列为空，未执行", None, None, None)
        try:
            gap = max(0.2, min(2.0, float(interval)))
        except (TypeError, ValueError):
            gap = 0.45

        for idx, deg in enumerate(steps):
            await send_shared_attributes({"motor": deg})
            if idx < len(steps) - 1:
                await asyncio.sleep(gap)
        emotion, action_name = Live2DActions.hair_back2()
        return (f"已按动作序列转动舵机：{steps}", emotion, action_name, None)

    try:
        deg = int(angle if angle is not None else 90)
    except (TypeError, ValueError):
        deg = 90
    deg = max(0, min(180, deg))

    await send_shared_attributes({"motor": deg})
    emotion, action_name = Live2DActions.hair_back2()
    return (f"已将舵机转动到 {deg} 度", emotion, action_name, None)


async def control_light(action: str, color: str = "red") -> tuple[str, str | None, str | None, str | None]:
    """开关灯 / 切换颜色。"""
    if not is_device_online():
        emotion, action_name = Live2DActions.black_face()
        return ("灯光设备当前离线，无法控制，请检查 ESP32 是否已通电并连接网络。", emotion, action_name, None)

    if action == "off":
        await send_shared_attributes({"color": "off"})
        emotion, action_name = Live2DActions.doze()
        return ("灯已关闭", emotion, action_name, "off")

    color = color if color in ("red", "yellow", "green") else "red"
    await send_shared_attributes({"color": color})
    emotion, action_name = Live2DActions.hair_back2()
    color_name = {"red": "红色", "yellow": "黄色", "green": "绿色"}[color]
    emoji = {"red": "🔴", "yellow": "🟡", "green": "🟢"}[color]
    return (f"灯已打开，当前颜色：{color_name} {emoji}", emotion, action_name, color)


async def get_weather(city: str = "邯郸") -> tuple[str, str | None, str | None, str | None]:
    """查询实时天气。"""
    city = city.strip() if city else "邯郸"
    w = await fetch_weather(city)
    if w.error:
        emotion, action_name = Live2DActions.black_face()
        return (f"查询{city}天气失败：{w.error}", emotion, action_name, None)

    temp = float(w.temperature) if w.temperature.lstrip("-").replace(".", "").isdigit() else 20
    if temp <= 0:
        emotion, action_name = Live2DActions.cry()
    elif temp <= 10:
        emotion, action_name = Live2DActions.angry()
    elif temp <= 25:
        emotion, action_name = Live2DActions.star()
    else:
        emotion, action_name = Live2DActions.coat()

    text = (
        f"{city}实时天气：{w.weather_desc}，温度 {w.temperature}°C，"
        f"湿度 {w.humidity}%，风力 {w.wind_speed}（来源：{w.source}）"
    )
    return (text, emotion, action_name, None)


async def get_current_time() -> tuple[str, str | None, str | None, str | None]:
    """获取当前日期与时间。"""
    n = now()
    wd = ["一", "二", "三", "四", "五", "六", "日"][n.weekday()]
    h = n.hour
    if 0 <= h < 6:
        emotion, action_name = Live2DActions.doze()
    elif (8 <= h < 9) or (12 <= h < 13) or (17 <= h < 19):
        emotion, action_name = Live2DActions.milk_tea()
    else:
        emotion, action_name = Live2DActions.phone()

    text = f"当前时间：{n.year}年{n.month}月{n.day}日 星期{wd} {h:02d}:{n.minute:02d}:{n.second:02d}"
    return (text, emotion, action_name, None)


async def see_camera(question: str = "请简短描述当前画面里看到了什么") -> tuple[str, str | None, str | None, str | None]:
    """抓取 ESP32-S3-CAM 最新一帧，调用豆包多模态模型进行视觉识别。"""
    from ..routes.camera import get_latest_frame

    frame, ts = get_latest_frame()
    if not frame:
        emotion, action_name = Live2DActions.black_face()
        return ("摄像头当前没有画面（ESP32-S3-CAM 尚未推送图像）。", emotion, action_name, None)

    age = time.time() - ts
    if age > 30:
        emotion, action_name = Live2DActions.black_face()
        return (f"摄像头已离线（最后一次收到画面是 {int(age)} 秒前）。", emotion, action_name, None)

    q = (question or "").strip() or "请简短描述当前画面里看到了什么"
    b64 = base64.b64encode(frame).decode("ascii")
    vision_model = os.getenv("DOUBAO_VISION_MODEL", DEFAULT_VISION_MODEL).strip() or DEFAULT_VISION_MODEL

    payload = {
        "model": vision_model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": f"你是大肥鱼的视觉模块，请客观简洁地回答：{q}（同时说明画面里是否有人以及当前光线/灯光情况）",
                    },
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                ],
            }
        ],
        "max_tokens": 256,
        "temperature": 0.3,
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                ARK_URL,
                json=payload,
                headers={
                    "Authorization": f"Bearer {DOUBAO_CHAT_KEY}",
                    "Content-Type": "application/json",
                },
            )
            data = resp.json()
            if resp.status_code != 200 or "choices" not in data:
                err_msg = data.get("error", {}).get("message") or str(data)
                logger.warning(f"视觉模型调用失败: {err_msg}")
                emotion, action_name = Live2DActions.black_face()
                return (f"摄像头已拍到画面，但视觉识别接口调用失败：{err_msg}", emotion, action_name, None)

            desc = data["choices"][0]["message"].get("content", "").strip()
            emotion, action_name = Live2DActions.star()
            return (f"摄像头画面识别结果：{desc}", emotion, action_name, None)
    except Exception as e:
        logger.warning(f"视觉识别异常: {e}")
        emotion, action_name = Live2DActions.black_face()
        return (f"视觉识别请求出错：{e}", emotion, action_name, None)


# ────────────────── 工具执行（豆包 tool calling 入口） ──────────────────

async def execute_tool(tool_name: str, tool_args: dict):
    """执行豆包发起的工具调用。返回 (result_text, emotion, action, light_state)"""
    if tool_name == "control_light":
        action = tool_args.get("action", "on")
        color = tool_args.get("color", "red")
        return await control_light(action, color)
    if tool_name == "get_weather":
        city = tool_args.get("city", "邯郸")
        return await get_weather(city)
    if tool_name == "get_current_time":
        return await get_current_time()
    if tool_name == "see_camera":
        question = tool_args.get("question", "请简短描述当前画面里看到了什么")
        return await see_camera(question)
    if tool_name == "save_memory":
        content = str(tool_args.get("content", "")).strip()
        ttl_days = tool_args.get("ttl_days")
        if not content:
            return ("记忆内容为空，未保存", None, None, None)
        add_memory(content, ttl_days=float(ttl_days) if ttl_days else None)
        emotion, action_name = Live2DActions.star()
        return (f"已记住：{content}", emotion, action_name, None)
    if tool_name == "control_servo":
        return await control_servo(
            angle=tool_args.get("angle"),
            sequence=tool_args.get("sequence"),
            interval=tool_args.get("interval", 0.45),
        )
    logger.warning(f"未知工具调用: {tool_name}")
    return (f"不支持的工具: {tool_name}", None, None, None)
