"""灯光控制 Schema"""
from pydantic import BaseModel


class ControlRequest(BaseModel):
    """灯光颜色控制请求：red / yellow / green / off"""
    color: str
