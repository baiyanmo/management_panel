"""FastAPI 入口"""
import os
import sys
from pathlib import Path

# 支持直接 python main.py 运行：把 backend/ 加入 sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from src.tools import weather
from src.routes import chat
from src.routes import tts
from src.routes import light
from src.routes import pet
from src.routes import camera
from src.routes import openai_compat
from src.routes import mqtt_page
from src.tools.mqtt_light import start_mqtt_broker, stop_mqtt_broker
from src.tools.memory import start_memory_cleanup, stop_memory_cleanup

app = FastAPI(title="大肥鱼控制系统 API")


@app.on_event("startup")
async def _on_startup():
    await start_mqtt_broker()
    await start_memory_cleanup()


@app.on_event("shutdown")
async def _on_shutdown():
    await stop_memory_cleanup()
    await stop_mqtt_broker()

# CORS 允许前端跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def api_key_guard(request: Request, call_next):
    """公网统一访问密钥校验（桌面挂件 / 网页 / 小程序共用 .env 中的 API_ACCESS_KEY）"""
    if request.method == "OPTIONS" or request.url.path in ("/api/auth/login", "/api/thingsboard"):
        return await call_next(request)
    expected = os.getenv("API_ACCESS_KEY", "").strip()
    if expected and (request.url.path.startswith("/api") or request.url.path.startswith("/v1")):
        auth = request.headers.get("authorization", "")
        bearer = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
        x_key = request.headers.get("x-api-key", "").strip()
        q_token = request.query_params.get("token", "").strip()
        if bearer != expected and x_key != expected and q_token != expected:
            return JSONResponse(status_code=401, content={"detail": "Unauthorized: invalid API_ACCESS_KEY"})
    return await call_next(request)


@app.post("/api/auth/login")
async def web_login(request: Request):
    """网页端账号密码登录（默认账号 pxfish，密码同 API_ACCESS_KEY，均可在 .env 覆盖）"""
    body = await request.json()
    username = str(body.get("username", "")).strip()
    password = str(body.get("password", "")).strip()
    expected_user = os.getenv("ADMIN_USERNAME", "670276451@qq.com").strip()
    expected_key = os.getenv("API_ACCESS_KEY", "").strip()
    expected_pass = os.getenv("ADMIN_PASSWORD", expected_key).strip()
    if username != expected_user or (expected_pass and password != expected_pass):
        return JSONResponse(status_code=401, content={"ok": False, "detail": "账号或密码错误"})
    return {"ok": True, "username": expected_user, "token": expected_key or password}

# 挂载路由
app.include_router(weather.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(tts.router, prefix="/api")
app.include_router(light.router, prefix="/api")
app.include_router(pet.router, prefix="/api")
app.include_router(camera.router, prefix="/api")
app.include_router(openai_compat.router, prefix="/v1")
app.include_router(mqtt_page.router)

# 挂载打包后的前端控制面板（存在 web_dist/ 时可直接访问 /web/）
_WEB_DIST_DIR = Path(__file__).resolve().parent.parent / "web_dist"
if _WEB_DIST_DIR.is_dir():
    app.mount("/web", StaticFiles(directory=str(_WEB_DIST_DIR), html=True), name="web")

# 挂载 dsh-pet 透明 webm 动画目录，供前端直接播放（零复制）
_main_parents = Path(__file__).resolve().parents
_PET_WEBM_DIR = (_main_parents[3] if len(_main_parents) > 3 else _main_parents[-1]) / "dsh-pet" / "dsh-pet" / "assets" / "webm"
if _PET_WEBM_DIR.is_dir():
    app.mount("/api/pet-webm", StaticFiles(directory=str(_PET_WEBM_DIR)), name="pet-webm")


if __name__ == "__main__":
    import os
    import uvicorn
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8001"))
    reload = os.getenv("RELOAD", "false").lower() == "true"
    uvicorn.run("src.main:app", host=host, port=port, reload=reload)
    
