"""灯光控制路由（纯 MQTT / Mosquitto）"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from ..schemas.light import ControlRequest
from ..tools.mqtt_light import (
    send_shared_attributes,
    get_latest_attribute_value,
    get_mqtt_dashboard_state,
    set_device_token,
)

router = APIRouter()


@router.get("/light/status")
async def get_light_status():
    """查询当前灯光状态"""
    color, raw = await get_latest_attribute_value("color")
    if not color:
        return {"status": "success", "color": "unknown", "msg": "无设备数据"}
    return {"status": "success", "color": color, "msg": str(raw)}


@router.get("/light/dashboard")
async def get_light_dashboard():
    """供轻量 MQTT 展示页读取实时状态与报文日志"""
    return get_mqtt_dashboard_state()


class TokenUpdateReq(BaseModel):
    token: str


@router.post("/light/token")
async def update_device_token(req: TokenUpdateReq):
    """更新设备 LIGHT002 的 Access Token"""
    tok = req.token.strip()
    if not tok:
        raise HTTPException(status_code=400, detail="token cannot be empty")
    return {"status": "success", "access_token": set_device_token(tok)}


@router.post("/light/control")
async def control_light(req: ControlRequest):
    """发送灯光颜色到 MQTT：red / yellow / green / off"""
    color = req.color.lower()
    if color not in ("red", "yellow", "green", "off"):
        raise HTTPException(status_code=400, detail="color must be red, yellow, green, or off")
    if not await send_shared_attributes({"color": color}):
        raise HTTPException(status_code=500, detail="Failed to control light via MQTT")
    return {"status": "success", "color": color}
