"""ThingsBoard REST API 异步通信层 — 属性下发、状态读取与遥测查询"""
import logging
import httpx
from ..config import (
    THINGSBOARD_URL,
    THINGSBOARD_USERNAME,
    THINGSBOARD_PASSWORD,
    THINGSBOARD_DEVICE_ID,
)

logger = logging.getLogger(__name__)

# 内存缓存 JWT Token（过期遇到 401 时自动刷新）
_cached_token: str | None = None


async def _login(client: httpx.AsyncClient) -> str | None:
    """使用租户账号密码登录 ThingsBoard 获取 JWT Token"""
    global _cached_token
    if not THINGSBOARD_URL or not THINGSBOARD_USERNAME or not THINGSBOARD_PASSWORD:
        logger.error("ThingsBoard 登录配置不完整，请检查 backend/.env")
        return None
    try:
        resp = await client.post(
            f"{THINGSBOARD_URL.rstrip('/')}/api/auth/login",
            json={"username": THINGSBOARD_USERNAME, "password": THINGSBOARD_PASSWORD},
            timeout=10.0,
        )
        resp.raise_for_status()
        _cached_token = resp.json().get("token")
        return _cached_token
    except Exception as e:
        logger.exception(f"ThingsBoard 登录失败: {e}")
        _cached_token = None
        return None


async def _request(method: str, path: str, **kwargs) -> httpx.Response | None:
    """带自动登录与 401 重试的 ThingsBoard REST 请求封装"""
    global _cached_token
    url = f"{THINGSBOARD_URL.rstrip('/')}{path}"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            token = _cached_token or await _login(client)
            if not token:
                return None

            headers = dict(kwargs.pop("headers", {}))
            headers["X-Authorization"] = f"Bearer {token}"

            resp = await client.request(method, url, headers=headers, **kwargs)
            if resp.status_code == 401:
                token = await _login(client)
                if not token:
                    return None
                headers["X-Authorization"] = f"Bearer {token}"
                resp = await client.request(method, url, headers=headers, **kwargs)
            return resp
    except Exception as e:
        logger.exception(f"ThingsBoard 请求失败 ({method} {path}): {e}")
        return None


async def send_shared_attributes(attrs: dict, device_id: str | None = None) -> bool:
    """向设备下发共享属性（SHARED_SCOPE），ESP32 订阅 v1/devices/me/attributes 即可实时收到"""
    target_id = device_id or THINGSBOARD_DEVICE_ID
    if not target_id:
        logger.error("未配置 THINGSBOARD_DEVICE_ID")
        return False

    resp = await _request(
        "POST",
        f"/api/plugins/telemetry/DEVICE/{target_id}/attributes/SHARED_SCOPE",
        json=attrs,
    )
    if resp is not None and resp.status_code == 200:
        logger.info(f"ThingsBoard 下发共享属性成功: device={target_id}, attrs={attrs}")
        return True
    status = resp.status_code if resp is not None else "no_response"
    body = resp.text if resp is not None else ""
    logger.error(f"ThingsBoard 下发共享属性失败: status={status}, body={body}")
    return False


async def get_device_attributes(
    keys: list[str] | None = None,
    scope: str = "SHARED_SCOPE",
    device_id: str | None = None,
) -> list[dict]:
    """读取设备指定作用域的属性列表，返回 ThingsBoard 原始 [{key, value, lastUpdateTs}, ...]"""
    target_id = device_id or THINGSBOARD_DEVICE_ID
    if not target_id:
        logger.error("未配置 THINGSBOARD_DEVICE_ID")
        return []

    params = {"keys": ",".join(keys)} if keys else None
    resp = await _request(
        "GET",
        f"/api/plugins/telemetry/DEVICE/{target_id}/values/attributes/{scope}",
        params=params,
    )
    if resp is not None and resp.status_code == 200:
        return resp.json()
    return []


async def get_latest_attribute_value(
    key: str,
    device_id: str | None = None,
) -> tuple[str | None, dict | None]:
    """同时读取 CLIENT_SCOPE（设备实报）与 SHARED_SCOPE（云端下发），按 lastUpdateTs 取最新值"""
    client_attrs = await get_device_attributes(keys=[key], scope="CLIENT_SCOPE", device_id=device_id)
    shared_attrs = await get_device_attributes(keys=[key], scope="SHARED_SCOPE", device_id=device_id)

    candidates = [item for item in (client_attrs + shared_attrs) if item.get("key") == key]
    if not candidates:
        return None, None
    latest = max(candidates, key=lambda x: x.get("lastUpdateTs", 0))
    return str(latest.get("value")), latest


async def get_latest_telemetry(
    keys: list[str] | None = None,
    device_id: str | None = None,
) -> dict:
    """读取设备最新遥测数据（供后续温湿度/光照等传感器使用）"""
    target_id = device_id or THINGSBOARD_DEVICE_ID
    if not target_id:
        return {}

    params = {"keys": ",".join(keys)} if keys else None
    resp = await _request(
        "GET",
        f"/api/plugins/telemetry/DEVICE/{target_id}/values/timeseries",
        params=params,
    )
    if resp is not None and resp.status_code == 200:
        return resp.json()
    return {}
