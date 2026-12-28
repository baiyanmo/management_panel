# 大肥鱼控制系统（Software 项目记忆）

> 最后更新：2026-12-25
> 项目路径：`b:\彭曦瑜毕业设计\software`

## 1. 项目概览

本项目是「大肥鱼控制系统」的软件部分，包含三个子项目：

| 子项目 | 目录 | 技术栈 | 默认端口 / 运行方式 |
| --- | --- | --- | --- |
| 后端服务 | `backend/` | Python, FastAPI, Uvicorn, httpx, Pydantic | `http://127.0.0.1:8001` (`python src/main.py`) |
| Web 前端（Live2D 大肥鱼控制端） | `web/` | Vite 5, TypeScript 5, PixiJS 6, `pixi-live2d-display` (Cubism 4), JSZip | `http://localhost:8000/web/` (`npm run dev`，`/api` 代理到 `8001`) |
| 微信小程序 | `miniprogram/` | 微信原生小程序（WXML / WXSS / JS） | 微信开发者工具导入，直连 `http://localhost:8001/api` |

---

## 2. 目录结构与核心模块

### 2.1 `backend/`（FastAPI 后端）

```text
backend/
├── .env                    # 环境变量（含各类 API Key，切勿提交到仓库）
├── requirements.txt        # FastAPI / uvicorn / sqlalchemy / pydantic / httpx 等
├── crud/                   # 目前为空目录（预留数据库 CRUD）
└── src/
    ├── main.py             # FastAPI 入口，CORS 全放开，挂载 /api 路由，端口 8001
    ├── config.py           # 从 .env 读取配置
    ├── routes/
    │   ├── chat.py         # POST /api/chat：本地正则工具 + 火山方舟豆包大模型 + Function Calling
    │   ├── light.py        # GET /api/light/status, POST /api/light/control（ThingsBoard）
    │   └── tts.py          # POST /api/tts：火山引擎声音复刻大模型 TTS（返回 audio/mpeg）
    ├── schemas/
    │   ├── chat.py         # ChatMessage, ChatRequest, ChatOut（含 emotion/action/light）
    │   ├── light.py        # ControlRequest(color: str)
    │   └── weather.py      # WeatherOut
    └── tools/
        ├── actions.py          # Live2DActions：水色小熊动作与表情映射表（后期将替换为大肥鱼 dsh-pet）
        ├── llm_tools.py        # 豆包 Function Calling 工具定义与执行（control_light）
        ├── patterns.py         # 天气 / 灯光 / 时间 / 日期 / 景点 正则词库
        ├── thingsboard_api.py  # ThingsBoard REST API 异步封装（共享属性下发 / 属性与遥测读取）
        ├── time.py             # 本地时间工具
        └── weather.py          # GET /api/weather + fetch_weather()（高德天气 API）
```

**环境变量清单（`backend/src/config.py` 读取，值存放在 `backend/.env`）：**
- `AMAP_KEY`：高德地图天气 API Key
- `DOUBAO_KEY`：火山方舟豆包大模型 API Key（模型端点：`ep-20260607142413-sd26g`）
- `TTS_KEY`：火山引擎语音合成 API Key（资源 `seed-icl-2.0`，模型 `seed-tts-2.0-expressive`，复刻音色 `S_965xcsj72`）
- `THINGSBOARD_URL` / `THINGSBOARD_USERNAME` / `THINGSBOARD_PASSWORD` / `THINGSBOARD_DEVICE_ID` / `THINGSBOARD_ACCESS_TOKEN`：本地 Docker ThingsBoard CE 通信配置（设备 `LIGHT002`，属性键 `color`）

**API 路由总览（前缀均为 `/api`）：**
- `POST /api/chat`
  - 优先匹配 `TOOLS` 正则词库：
    - `WEATHER`：查高德实时天气（默认城市「邯郸」），按雨/温度/雪/风/雾霾定制回复与 Live2D 表情动作。
    - `TIME` / `DATE`：本地报时/日期，按时段触发不同 Live2D 动作（如深夜 `doze`、饭点 `milk_tea`）。
    - `LIGHT`：解析开关及红/绿/蓝颜色，调用 `control_light()` 推送到 ThingsBoard 设备 `LIGHT002`。
    - `SCENERY`：`passthrough=True`，仅注入 `black_hair` 表情，回复内容交由豆包生成。
  - 未命中本地工具时调用火山方舟豆包（人设：大肥鱼控制系统的 AI 助手「大肥鱼」）：
    - `stream=True`：原样转发 SSE 流（暂不支持 Function Calling）。
    - `stream=False`：携带 `LLM_TOOLS`（`control_light`）；若触发 tool_calls，则执行工具并二次请求豆包生成最终回复，同时返回 `emotion`、`action`、`light`。
- `GET /api/weather?city=邯郸`：实时天气查询。
- `POST /api/tts`：请求体 `{ "text": "..." }`，返回 24kHz MP3 二进制流。
- `GET /api/light/status`：查询 ThingsBoard `LIGHT002` 最新灯光状态（对比 `CLIENT_SCOPE` 与 `SHARED_SCOPE` 时间戳）。
- `POST /api/light/control`：请求体 `{ "color": "red" | "green" | "blue" | "off" }`，下发共享属性 `color` 至 ThingsBoard `LIGHT002`。

---

### 2.2 `web/`（Live2D Web 前端）

```text
web/
├── index.html                  # 标题栏 + #live2d-container + CDN 引入 live2dcubismcore.min.js
├── vite.config.ts              # base: '/web/', port: 8000, /api -> http://127.0.0.1:8001
├── package.json                # pixi.js 6.5, pixi-live2d-display 0.4, jszip 3.10
└── src/
    ├── main.ts                 # 入口：初始化 PixiJS、Live2D、HotelSidebar、ChatDialog、键盘/滚轮/拖放
    ├── api/client.ts           # 封装 /api/weather, /api/tts, /api/chat, /api/light/*, /api/rooms
    ├── model/
    │   ├── loader.ts           # 自定义 ZipLoader（自动补全松散 motion3/exp3，文件名 URI 编码）
    │   └── config.ts           # 缩放范围 0.1~3.0 与 fitToScreen
    ├── interaction/pointer.ts  # 视线追踪、拖拽移动（>5px）、点击触发随机 motion
    ├── ui/
    │   ├── HotelSidebar.ts/.css  # 左侧边栏：天气（30min 刷新）、房间状态（静态 C207）、灯光控制（5s 轮询）
    │   ├── ChatDialog.ts/.css    # 对话框：文字/Web Speech API 语音输入、TTS 自动朗读/单条播放、Live2D 联动
    │   └── ControlPanel.ts/.css  # 早期浮动控制面板（当前未在 main.ts 中挂载）
    └── models/                 # Live2D .zip 模型（默认加载 waifu-flat.zip；另有 water-bear-fixed.zip 等）
```

**交互与联动逻辑：**
- **灯光与画面亮度联动**：关灯（`off`）时 `#live2d-container` 设置 `filter: brightness(0.25)`，开灯恢复 `brightness(1)`。聊天触发灯光后通过 `sidebar.applyLightFromChat()` 同步 UI，避免重复请求 ThingsBoard。
- **快捷键**：`1-9` 播放动作（`3-9` 兼容第 21~27 个溢出表情），`Q-P` / `Shift+Q-P` 切换第 1/2 页表情，`0` 重置动作与表情。
- **模型切换**：支持直接将 `.zip` 模型拖放到浏览器窗口热替换。

---

### 2.3 `miniprogram/`（微信小程序）

```text
miniprogram/
├── app.json / app.js / app.wxss   # 深蓝科技风主题（#0a1628 / #00e5ff），3 个 TabBar
├── utils/request.js               # wx.request 封装，BASE_URL = 'http://localhost:8001'
└── pages/
    ├── home/                      # 首页：展示邯郸天气，跳转大肥鱼对话与灯光控制
    ├── chat/                      # 大肥鱼对话：维护 chatHistory 实现多轮对话（stream: false）+ 语音输入
    ├── light/                     # 灯光控制：0-4 档位按钮（本地 storage 记录档位）
    └── me/                        # 我的：版本与功能说明
```

---

## 3. 已知问题与待完善项

1. **小程序灯光接口参数不匹配（需修复）**
   - `miniprogram/pages/light/index.js` 调用 `POST /api/light/control` 发送的是 `{ state: isOn }`（0-4 档位开关模型）。
   - `backend/src/routes/light.py` 实际接收的是 `{ color: "red" | "green" | "blue" | "off" }`。小程序直接调用会触发 `422 Unprocessable Entity`。
2. **Web 端聊天为单轮无记忆**
   - `web/src/ui/ChatDialog.ts` 每次仅发送 `[{ role: 'user', content: text }]`，未携带历史上下文（小程序端已维护 `chatHistory`）。
3. **房间管理模块尚未贯通后端**
   - `web/src/api/client.ts` 已定义 `fetchRooms`（`/api/rooms`），`HotelSidebar.ts` 目前写死展示 `C207` 房间状态；`backend/crud/` 为空，尚未实现数据库模型与 `/api/rooms` 路由。
4. **Live2D 动作表情与默认模型不完全匹配**
   - `backend/src/tools/actions.py` 针对「水色小熊」模型编写了全部中文动作/表情名，而 `web/src/model/loader.ts` 默认加载的是 `waifu-flat.zip`（目录中已存在 `water-bear-fixed.zip`）。
5. **小程序语音识别插件未配置且调用逻辑有误**
   - `miniprogram/pages/chat/index.js` 使用了 `requirePlugin('WechatSI')`，但 `app.json` 未声明 `plugins`；且代码在 `wx.getRecorderManager().onStop` 之后才调用 `WechatSI` 的 `manager.start()`，二者生命周期重叠。
6. **遗留/未启用代码**
   - `backend/src/tools/rest.py`（ThingsBoard 客户端，`tb_rest_client` 未写入 `requirements.txt`）。
   - `web/src/ui/ControlPanel.ts`（早期控制面板，未挂载）。
   - `web/.claude/projects/B--2dlive/memory/`（早期纯 Live2D 查看器时期的旧记忆文件）。

---

## 4. 启动方式速查

```powershell
# 1. 启动后端 (端口 8001)
cd b:\彭曦瑜毕业设计\software\backend
python src/main.py

# 2. 启动 Web 前端 (端口 8000, 访问 http://localhost:8000/web/)
cd b:\彭曦瑜毕业设计\software\web
npm run dev

# 3. 微信小程序
# 使用微信开发者工具打开 b:\彭曦瑜毕业设计\software\miniprogram
```
