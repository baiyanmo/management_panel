"""灯光控制路由（完整版 ThingsBoard CE）"""
from fastapi import APIRouter, HTTPException
from ..schemas.light import ControlRequest
from ..tools.thingsboard_api import send_shared_attributes, get_latest_attribute_value

router = APIRouter()


@router.get("/light/status")
async def get_light_status():
    """查询 ThingsBoard 设备灯光状态（优先取客户端上报与共享属性中最新一条）"""
    color, raw = await get_latest_attribute_value("color")
    if not color:
        return {"status": "success", "color": "unknown", "msg": "无设备数据"}
    return {"status": "success", "color": color, "msg": str(raw)}


@router.post("/light/control")
async def control_light(req: ControlRequest):
    """发送灯光颜色到 ThingsBoard：red / yellow / green / off"""
    color = req.color.lower()
    if color not in ("red", "yellow", "green", "off"):
        raise HTTPException(status_code=400, detail="color must be red, yellow, green, or off")
    if not await send_shared_attributes({"color": color}):
        raise HTTPException(status_code=500, detail="Failed to control light via ThingsBoard")
    return {"status": "success", "color": color}
