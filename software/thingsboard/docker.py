"""ThingsBoard Docker 容器启停与防火墙放行封装脚本

默认直接运行 `python docker.py` 执行：
  1. 检查并放行 Windows 防火墙 1883 端口（如尚未放行）
  2. 执行 `docker compose up -d`

也支持子命令：up / down / restart / status / logs / firewall
"""

import ctypes
from pathlib import Path
import subprocess
import sys

WORK_DIR = Path(__file__).resolve().parent
FIREWALL_RULE_NAME = "ThingsBoard MQTT 1883"

COMMANDS = {
    "up": ["docker", "compose", "up", "-d"],
    "down": ["docker", "compose", "down"],
    "restart": ["docker", "compose", "restart"],
    "status": ["docker", "compose", "ps"],
    "logs": ["docker", "compose", "logs", "-f", "--tail", "100"],
}


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def ensure_firewall_rule() -> int:
    """检查并放行 Windows 防火墙 TCP 1883 入站端口"""
    check_cmd = [
        "powershell",
        "-NoProfile",
        "-Command",
        f'if (Get-NetFirewallRule -DisplayName "{FIREWALL_RULE_NAME}" -ErrorAction SilentlyContinue) {{ exit 0 }} else {{ exit 1 }}',
    ]
    if subprocess.run(check_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        print(f"[Firewall] 防火墙规则已存在：{FIREWALL_RULE_NAME}")
        return 0

    add_rule_ps = (
        f'New-NetFirewallRule -DisplayName "{FIREWALL_RULE_NAME}" '
        "-Direction Inbound -Protocol TCP -LocalPort 1883 -Action Allow"
    )
    print(f"[Firewall] 正在添加防火墙放行规则：{FIREWALL_RULE_NAME} (TCP 1883)")

    if is_admin():
        res = subprocess.run(["powershell", "-NoProfile", "-Command", add_rule_ps])
        return res.returncode

    # 非管理员权限时，通过 UAC 弹窗提权执行
    print("[Firewall] 需要管理员权限，请在弹出的 UAC 窗口中点击「是」...")
    elevate_ps = (
        f"Start-Process powershell -Verb RunAs -Wait "
        f"-ArgumentList '-NoProfile', '-Command', '{add_rule_ps}'"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-Command", elevate_ps])
    return res.returncode


def main() -> int:
    action = sys.argv[1].lower() if len(sys.argv) > 1 else "up"

    if action == "firewall":
        return ensure_firewall_rule()

    if action not in COMMANDS:
        print(f"未知命令: {action}")
        print(f"可用命令: {', '.join(COMMANDS.keys())}, firewall（不传参数默认执行 up）")
        return 1

    if action == "up":
        ensure_firewall_rule()

    cmd = COMMANDS[action]
    print(f"[ThingsBoard] 执行: {' '.join(cmd)} (目录: {WORK_DIR})")
    try:
        result = subprocess.run(cmd, cwd=WORK_DIR)
        return result.returncode
    except FileNotFoundError:
        print("错误：未找到 docker 命令，请确认 Docker Desktop 已安装并加入 PATH。")
        return 1
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
