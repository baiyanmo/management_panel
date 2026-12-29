"""轻量级 ThingsBoard-MQTT 协议兼容 Broker（内置监听 1883 端口）
完全复刻 ThingsBoard 行为：
- 设备发往 v1/devices/me/attributes -> 存为客户端属性（CLIENT_SCOPE），绝不回推（杜绝回环闪烁）
- 平台下发共享属性 -> 存为共享属性（SHARED_SCOPE）并推送给订阅了 v1/devices/me/attributes 的在线设备
- 设备发往 v1/devices/me/telemetry -> 存为最新遥测（TELEMETRY）
"""
import asyncio
import json
import logging
import os
import struct
import time
from collections import deque
from typing import Any

logger = logging.getLogger(__name__)

MQTT_BIND_HOST = os.getenv("MQTT_BIND_HOST", "0.0.0.0")
MQTT_BIND_PORT = int(os.getenv("MQTT_BIND_PORT", "1883"))
ATTR_TOPIC = "v1/devices/me/attributes"
TELEMETRY_TOPIC = "v1/devices/me/telemetry"

_device_token: str = os.getenv("THINGSBOARD_ACCESS_TOKEN", "").strip() or "dxDWsXQER11yppCsVCzm"
_server: asyncio.Server | None = None
_clients: dict[str, dict[str, Any]] = {}  # client_id -> {writer, token, subs, connected_at, addr}

# 复刻 ThingsBoard 设备属性与遥测存储
_shared_attrs: dict[str, dict[str, Any]] = {}   # key -> {value, ts}
_client_attrs: dict[str, dict[str, Any]] = {}   # key -> {value, ts}
_telemetry: dict[str, dict[str, Any]] = {}      # key -> {value, ts}
_event_logs: deque[dict[str, Any]] = deque(maxlen=60)


def _now_str(ts: float | None = None) -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts or time.time()))


def _record_log(direction: str, topic: str, payload: str, client_id: str = "LIGHT002"):
    _event_logs.appendleft({
        "time": time.strftime("%H:%M:%S", time.localtime()),
        "direction": direction,
        "client_id": client_id,
        "topic": topic,
        "payload": payload,
    })


def _encode_remaining_length(length: int) -> bytes:
    out = bytearray()
    while True:
        byte = length % 128
        length //= 128
        if length > 0:
            byte |= 0x80
        out.append(byte)
        if length == 0:
            break
    return bytes(out)


def _build_publish_packet(topic: str, payload: str) -> bytes:
    topic_b = topic.encode("utf-8")
    payload_b = payload.encode("utf-8")
    body = struct.pack("!H", len(topic_b)) + topic_b + payload_b
    return bytes([0x30]) + _encode_remaining_length(len(body)) + body


async def _read_remaining_length(reader: asyncio.StreamReader) -> int:
    multiplier = 1
    value = 0
    while True:
        b = await reader.readexactly(1)
        encoded = b[0]
        value += (encoded & 0x7F) * multiplier
        if (encoded & 0x80) == 0:
            return value
        multiplier *= 128


def _read_utf8(buf: bytes, offset: int) -> tuple[str, int]:
    if offset + 2 > len(buf):
        return "", len(buf)
    ln = struct.unpack("!H", buf[offset:offset + 2])[0]
    offset += 2
    s = buf[offset:offset + ln].decode("utf-8", errors="ignore")
    return s, offset + ln


async def _handle_mqtt_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    peer = writer.get_extra_info("peername")
    addr = f"{peer[0]}:{peer[1]}" if peer else "unknown"
    client_id = f"dev-{int(time.time() * 1000) % 10000}"
    try:
        while True:
            fixed = await reader.readexactly(1)
            pkt_type = (fixed[0] >> 4) & 0x0F
            flags = fixed[0] & 0x0F
            rem_len = await _read_remaining_length(reader)
            payload = await reader.readexactly(rem_len) if rem_len > 0 else b""

            if pkt_type == 1:  # CONNECT
                proto, pos = _read_utf8(payload, 0)
                if pos + 4 <= len(payload):
                    connect_flags = payload[pos + 1]
                    pos += 4  # proto_level(1) + flags(1) + keepalive(2)
                    cid, pos = _read_utf8(payload, pos)
                    if cid:
                        client_id = cid
                    if connect_flags & 0x04:  # will flag
                        _, pos = _read_utf8(payload, pos)
                        _, pos = _read_utf8(payload, pos)
                    token = ""
                    if connect_flags & 0x80:  # username (ThingsBoard Access Token)
                        token, pos = _read_utf8(payload, pos)
                else:
                    token = ""

                # 按 ThingsBoard 逻辑校验 Access Token
                if _device_token and token != _device_token:
                    writer.write(b"\x20\x02\x00\x04")  # CONNACK: Bad User Name or Password
                    await writer.drain()
                    logger.warning(f"[tb-mqtt] 拒绝未授权连接: {client_id} ({addr})")
                    _record_log("鉴权拒绝", "CONNECT", f"invalid token from {addr}", client_id)
                    break

                _clients[client_id] = {
                    "writer": writer,
                    "token": token,
                    "subs": set(),
                    "connected_at": time.time(),
                    "addr": addr,
                }
                writer.write(b"\x20\x02\x00\x00")  # CONNACK: Connection Accepted
                await writer.drain()
                logger.info(f"[tb-mqtt] 设备上线: {client_id} ({addr})")
                _record_log("设备上线", "CONNECT", f"addr={addr} token={token[:6]}***" if token else f"addr={addr}", client_id)

            elif pkt_type == 8:  # SUBSCRIBE
                if len(payload) >= 2:
                    pkt_id = struct.unpack("!H", payload[:2])[0]
                    pos = 2
                    grant_codes = bytearray()
                    while pos < len(payload):
                        topic, pos = _read_utf8(payload, pos)
                        if pos < len(payload):
                            pos += 1  # requested QoS
                        if client_id in _clients:
                            _clients[client_id]["subs"].add(topic)
                        grant_codes.append(0x00)
                    suback = bytes([0x90]) + _encode_remaining_length(2 + len(grant_codes)) + struct.pack("!H", pkt_id) + bytes(grant_codes)
                    writer.write(suback)
                    await writer.drain()

            elif pkt_type == 3:  # PUBLISH (来自设备上报：客户端属性 / 遥测 — 绝不回推给设备)
                qos = (flags >> 1) & 0x03
                topic, pos = _read_utf8(payload, 0)
                if qos > 0 and pos + 2 <= len(payload):
                    pkt_id = struct.unpack("!H", payload[pos:pos + 2])[0]
                    pos += 2
                    writer.write(struct.pack("!BBH", 0x40, 2, pkt_id))  # PUBACK
                    await writer.drain()
                msg_str = payload[pos:].decode("utf-8", errors="ignore").strip()
                now = time.time()
                try:
                    data = json.loads(msg_str)
                except Exception:
                    data = None

                if topic == ATTR_TOPIC:
                    if isinstance(data, dict):
                        for k, v in data.items():
                            _client_attrs[k] = {"value": v, "ts": now}
                    _record_log("客户端属性", topic, msg_str, client_id)
                elif topic == TELEMETRY_TOPIC:
                    if isinstance(data, dict):
                        for k, v in data.items():
                            _telemetry[k] = {"value": v, "ts": now}
                    _record_log("遥测上报", topic, msg_str, client_id)
                else:
                    _record_log("设备上报", topic, msg_str, client_id)

            elif pkt_type == 12:  # PINGREQ
                writer.write(b"\xd0\x00")  # PINGRESP
                await writer.drain()

            elif pkt_type == 14:  # DISCONNECT
                break
    except (asyncio.IncompleteReadError, ConnectionResetError, BrokenPipeError):
        pass
    except Exception as e:
        logger.debug(f"[tb-mqtt] 客户端 {client_id} 异常断开: {e}")
    finally:
        if _clients.get(client_id, {}).get("writer") is writer:
            _clients.pop(client_id, None)
            _record_log("设备离线", "DISCONNECT", addr, client_id)
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass


async def start_mqtt_broker():
    """随 FastAPI 启动内置 ThingsBoard-MQTT 协议 Broker"""
    global _server
    if _server is not None:
        return
    try:
        _server = await asyncio.start_server(_handle_mqtt_client, MQTT_BIND_HOST, MQTT_BIND_PORT)
        logger.info(f"[tb-mqtt] 轻量 ThingsBoard MQTT Broker 已监听 {MQTT_BIND_HOST}:{MQTT_BIND_PORT}")
    except Exception as e:
        logger.error(f"[tb-mqtt] 启动监听 {MQTT_BIND_PORT} 失败: {e}")


async def stop_mqtt_broker():
    global _server
    if _server is not None:
        _server.close()
        await _server.wait_closed()
        _server = None


def is_device_online() -> bool:
    """检查当前是否有在线的 MQTT 灯光控制设备"""
    return len(_clients) > 0


async def send_shared_attributes(attributes: dict) -> bool:
    """下发共享属性到所有订阅了 v1/devices/me/attributes 的在线设备"""
    now = time.time()
    for k, v in attributes.items():
        _shared_attrs[k] = {"value": v, "ts": now}
    payload = json.dumps(attributes, ensure_ascii=False)
    pkt = _build_publish_packet(ATTR_TOPIC, payload)
    _record_log("共享属性下发", ATTR_TOPIC, payload, "Server")

    dead = []
    for cid, info in list(_clients.items()):
        if ATTR_TOPIC in info["subs"] or not info["subs"]:
            try:
                info["writer"].write(pkt)
                await info["writer"].drain()
            except Exception:
                dead.append(cid)
    for cid in dead:
        _clients.pop(cid, None)
    return True


async def get_latest_attribute_value(key: str) -> tuple[str | None, Any]:
    """按 ThingsBoard 逻辑对比 CLIENT_SCOPE 与 SHARED_SCOPE 最新时间戳"""
    c = _client_attrs.get(key)
    s = _shared_attrs.get(key)
    best = None
    if c and s:
        best = c if c["ts"] >= s["ts"] else s
    else:
        best = c or s
    if not best:
        return "off", {"color": "off"}
    return str(best["value"]), best


def set_device_token(new_token: str) -> str:
    global _device_token
    _device_token = new_token.strip()
    _record_log("凭据更新", "CREDENTIALS", f"token={_device_token[:6]}***", "Admin")
    return _device_token


def get_mqtt_dashboard_state() -> dict[str, Any]:
    """供复刻版 ThingsBoard 管理界面读取完整设备/属性/遥测/日志数据"""
    c = _client_attrs.get("color")
    s = _shared_attrs.get("color")
    best = (c if c["ts"] >= s["ts"] else s) if (c and s) else (c or s)
    color = str(best["value"]) if best else "off"

    devices = [
        {
            "client_id": cid,
            "addr": info["addr"],
            "token": info["token"] or _device_token,
            "connected_at": _now_str(info["connected_at"]),
            "active": True,
        }
        for cid, info in _clients.items()
    ]
    return {
        "broker": f"0.0.0.0:{MQTT_BIND_PORT}",
        "mqtt_connected": _server is not None,
        "device_id": "LIGHT002",
        "access_token": _device_token,
        "active": len(devices) > 0,
        "devices": devices,
        "color": color,
        "shared_attrs": [
            {"key": k, "value": v["value"], "ts": _now_str(v["ts"])}
            for k, v in _shared_attrs.items()
        ],
        "client_attrs": [
            {"key": k, "value": v["value"], "ts": _now_str(v["ts"])}
            for k, v in _client_attrs.items()
        ],
        "telemetry": [
            {"key": k, "value": v["value"], "ts": _now_str(v["ts"])}
            for k, v in _telemetry.items()
        ],
        "logs": list(_event_logs),
    }
