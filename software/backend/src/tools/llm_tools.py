"""豆包 Function Calling 工具定义 — 供大模型调用的外部能力"""
import logging
from .thingsboard_api import send_shared_attributes
from .actions import Live2DActions
from .weather import fetch_weather
from .time import now

logger = logging.getLogger(__name__)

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

LLM_TOOLS = [LIGHT_TOOL, WEATHER_TOOL, TIME_TOOL]


# ────────────────── 工具实现 ──────────────────

async def control_light(action: str, color: str = "red") -> tuple[str, str | None, str | None, str | None]:
    """开关灯 / 切换颜色。"""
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
    logger.warning(f"未知工具调用: {tool_name}")
    return (f"不支持的工具: {tool_name}", None, None, None)
