"""项目配置 — 从 .env 读取"""
import os
from dotenv import load_dotenv

load_dotenv()  # 读取 backend/.env

AMAP_WEATHER_KEY = os.getenv("AMAP_KEY", "")
DOUBAO_CHAT_KEY = os.getenv("DOUBAO_KEY", "")
TTS_KEY = os.getenv("TTS_KEY", "")
THINGSBOARD_URL = os.getenv("THINGSBOARD_URL", "https://thingsboard.cloud")
THINGSBOARD_USERNAME = os.getenv("THINGSBOARD_USERNAME", "tenant@thingsboard.org")
THINGSBOARD_PASSWORD = os.getenv("THINGSBOARD_PASSWORD", "tenant")
THINGSBOARD_DEVICE_ID = os.getenv("THINGSBOARD_DEVICE_ID", "")
THINGSBOARD_ACCESS_TOKEN = os.getenv("THINGSBOARD_ACCESS_TOKEN", "")
