"""高仿 ThingsBoard CE 设备管理后台 — GET /mqtt & GET /thingsboard"""
from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>ThingsBoard Lite · 大肥鱼物联网平台</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: Roboto, "Microsoft YaHei", system-ui, -apple-system, sans-serif;
      background: #eeeeee;
      color: #212121;
      height: 100vh;
      display: flex;
      overflow: hidden;
    }
    /* 左侧 ThingsBoard 经典深蓝导航栏 */
    .sidebar {
      width: 240px;
      background: #305680;
      color: rgba(255,255,255,0.85);
      display: flex;
      flex-direction: column;
      flex-shrink: 0;
      box-shadow: 2px 0 6px rgba(0,0,0,0.15);
      z-index: 10;
    }
    .brand {
      height: 64px;
      padding: 0 18px;
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 18px;
      font-weight: 600;
      color: #fff;
      background: #27476b;
      letter-spacing: 0.02em;
    }
    .nav { padding: 12px 0; flex: 1; }
    .nav-item {
      padding: 12px 20px;
      display: flex;
      align-items: center;
      gap: 12px;
      font-size: 14px;
      cursor: pointer;
      transition: background 0.15s;
    }
    .nav-item:hover { background: rgba(255,255,255,0.08); }
    .nav-item.active { background: rgba(255,255,255,0.16); color: #fff; font-weight: 500; border-left: 4px solid #64b5f6; padding-left: 16px; }
    .sidebar-foot { padding: 14px 18px; font-size: 12px; color: rgba(255,255,255,0.6); border-top: 1px solid rgba(255,255,255,0.1); }

    /* 右侧主区 */
    .main { flex: 1; display: flex; flex-direction: column; min-width: 0; }
    .topbar {
      height: 64px;
      background: #305680;
      color: #fff;
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 24px;
      box-shadow: 0 2px 4px rgba(0,0,0,0.12);
      flex-shrink: 0;
    }
    .topbar-title { font-size: 18px; font-weight: 500; }
    .topbar-right { display: flex; align-items: center; gap: 10px; font-size: 13px; }
    .topbar-right input {
      background: rgba(255,255,255,0.15);
      border: 1px solid rgba(255,255,255,0.3);
      color: #fff;
      padding: 6px 10px;
      border-radius: 4px;
      width: 140px;
      outline: none;
    }
    .topbar-right input::placeholder { color: rgba(255,255,255,0.65); }
    .btn {
      padding: 6px 14px;
      border: none;
      border-radius: 4px;
      background: #1976d2;
      color: #fff;
      font-size: 13px;
      cursor: pointer;
      transition: background 0.15s;
    }
    .btn:hover { background: #1565c0; }
    .btn-outline {
      background: #fff;
      color: #305680;
      border: 1px solid #cbd5e1;
    }
    .btn-outline:hover { background: #f1f5f9; }

    .content { flex: 1; padding: 20px 24px; overflow-y: auto; display: flex; flex-direction: column; gap: 18px; }
    .card {
      background: #fff;
      border-radius: 4px;
      box-shadow: 0 1px 3px rgba(0,0,0,0.12);
      overflow: hidden;
    }
    .card-header {
      padding: 16px 20px;
      border-bottom: 1px solid #e5e7eb;
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px;
    }
    .card-title { font-size: 16px; font-weight: 500; color: #1f2937; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: left; padding: 12px 20px; border-bottom: 1px solid #f0f0f0; }
    th { color: #6b7280; font-weight: 500; background: #fafafa; }
    tr:hover td { background: #f8fafc; }

    .pill {
      display: inline-block;
      padding: 3px 10px;
      border-radius: 12px;
      font-size: 12px;
      font-weight: 500;
    }
    .pill.active { background: #e8f5e9; color: #2e7d32; }
    .pill.inactive { background: #ffebee; color: #c62828; }

    /* 设备详情 Tabs */
    .tabs { display: flex; border-bottom: 1px solid #e5e7eb; padding: 0 20px; background: #fafafa; }
    .tab {
      padding: 12px 18px;
      font-size: 13px;
      font-weight: 500;
      color: #6b7280;
      cursor: pointer;
      border-bottom: 2px solid transparent;
    }
    .tab.active { color: #305680; border-bottom-color: #305680; }
    .tab-pane { padding: 18px 20px; display: none; }
    .tab-pane.active { display: block; }

    .lamp-bar {
      display: flex;
      align-items: center;
      gap: 16px;
      flex-wrap: wrap;
      padding-bottom: 16px;
      margin-bottom: 16px;
      border-bottom: 1px solid #f0f0f0;
    }
    .lamp-dot {
      width: 36px; height: 36px; border-radius: 50%;
      background: #9ca3af; border: 2px solid #e5e7eb; transition: all 0.25s;
    }
    .lamp-dot.red { background: #ef4444; box-shadow: 0 0 18px rgba(239,68,68,0.7); }
    .lamp-dot.yellow { background: #eab308; box-shadow: 0 0 18px rgba(234,179,8,0.7); }
    .lamp-dot.green { background: #22c55e; box-shadow: 0 0 18px rgba(34,197,94,0.7); }
    .lamp-btns { display: flex; gap: 8px; flex-wrap: wrap; margin-left: auto; }
    .mono { font-family: ui-monospace, Consolas, monospace; font-size: 12px; color: #475569; }
  </style>
</head>
<body>
  <aside class="sidebar">
    <div class="brand">🔷 ThingsBoard</div>
    <div class="nav">
      <div class="nav-item active" onclick="switchNav('devices', this)">📡 设备</div>
      <div class="nav-item" onclick="switchNav('logs', this)">📜 实时 MQTT 报文</div>
    </div>
    <div class="sidebar-foot">ThingsBoard Lite (MQTT 1883)<br/>大肥鱼控制系统专用版</div>
  </aside>

  <div class="main">
    <header class="topbar">
      <div class="topbar-title" id="pageTitle">设备管理</div>
      <div class="topbar-right">
        <span>访问密钥</span>
        <input id="apiKey" type="password" placeholder="pxfish" />
        <button class="btn" onclick="saveKey()">保存</button>
      </div>
    </header>

    <div class="content">
      <!-- 设备列表卡片 -->
      <div class="card" id="sec-devices">
        <div class="card-header">
          <div class="card-title">设备列表</div>
          <div style="display:flex;align-items:center;gap:10px">
            <span class="mono" id="brokerInfo">MQTT Broker: -</span>
            <button class="btn btn-outline" onclick="copyToken()">📋 复制访问令牌</button>
            <button class="btn" onclick="editToken()">🔑 管理凭据</button>
          </div>
        </div>
        <table>
          <thead>
            <tr>
              <th>设备名称</th>
              <th>设备配置</th>
              <th>状态</th>
              <th>连接地址</th>
              <th>访问令牌 (Access Token)</th>
              <th>上线时间</th>
            </tr>
          </thead>
          <tbody id="deviceTbody">
            <tr><td colspan="6" style="color:#9ca3af">加载中...</td></tr>
          </tbody>
        </table>
      </div>

      <!-- 设备详情卡片（复刻 ThingsBoard 共享属性 / 客户端属性 / 遥测） -->
      <div class="card" id="sec-detail">
        <div class="card-header">
          <div class="card-title">LIGHT002 — 设备详情与控制</div>
          <span id="statusPill" class="pill inactive">不活跃</span>
        </div>
        <div class="tabs">
          <div class="tab active" onclick="switchTab('shared', this)">共享属性 (SHARED_SCOPE)</div>
          <div class="tab" onclick="switchTab('client', this)">客户端属性 (CLIENT_SCOPE)</div>
          <div class="tab" onclick="switchTab('telemetry', this)">最新遥测 (TELEMETRY)</div>
        </div>

        <div class="tab-pane active" id="tab-shared">
          <div class="lamp-bar">
            <div id="lampDot" class="lamp-dot"></div>
            <div>
              <div style="font-size:12px;color:#6b7280">当前灯光状态</div>
              <div id="colorText" style="font-size:15px;font-weight:600">加载中...</div>
            </div>
            <div class="lamp-btns">
              <button class="btn btn-outline" onclick="setLight('red')">🔴 下发 red</button>
              <button class="btn btn-outline" onclick="setLight('yellow')">🟡 下发 yellow</button>
              <button class="btn btn-outline" onclick="setLight('green')">🟢 下发 green</button>
              <button class="btn btn-outline" onclick="setLight('off')">⚫ 下发 off</button>
            </div>
          </div>
          <table>
            <thead><tr><th>最后更新时间</th><th>键名 (Key)</th><th>值 (Value)</th></tr></thead>
            <tbody id="sharedTbody"></tbody>
          </table>
        </div>

        <div class="tab-pane" id="tab-client">
          <table>
            <thead><tr><th>最后更新时间</th><th>键名 (Key)</th><th>值 (Value)</th></tr></thead>
            <tbody id="clientTbody"></tbody>
          </table>
        </div>

        <div class="tab-pane" id="tab-telemetry">
          <table>
            <thead><tr><th>最后更新时间</th><th>键名 (Key)</th><th>值 (Value)</th></tr></thead>
            <tbody id="telemetryTbody"></tbody>
          </table>
        </div>
      </div>

      <!-- 实时 MQTT 报文日志 -->
      <div class="card" id="sec-logs" style="display:none">
        <div class="card-header">
          <div class="card-title">实时 MQTT 通信日志（每 2 秒自动刷新）</div>
        </div>
        <table>
          <thead><tr><th>时间</th><th>方向</th><th>客户端</th><th>主题 (Topic)</th><th>报文内容 (Payload)</th></tr></thead>
          <tbody id="logsTbody"></tbody>
        </table>
      </div>
    </div>
  </div>

  <script>
    const keyInput = document.getElementById('apiKey');
    keyInput.value = localStorage.getItem('dafeiyu_api_key') || '';
    function saveKey() {
      localStorage.setItem('dafeiyu_api_key', keyInput.value.trim());
      refresh();
    }
    function headers() {
      const k = localStorage.getItem('dafeiyu_api_key') || '';
      return k ? { 'X-API-Key': k, 'Content-Type': 'application/json' } : { 'Content-Type': 'application/json' };
    }
    function switchNav(sec, el) {
      document.querySelectorAll('.nav-item').forEach(i => i.classList.remove('active'));
      el.classList.add('active');
      document.getElementById('sec-devices').style.display = sec === 'devices' ? '' : 'none';
      document.getElementById('sec-detail').style.display = sec === 'devices' ? '' : 'none';
      document.getElementById('sec-logs').style.display = sec === 'logs' ? '' : 'none';
      document.getElementById('pageTitle').textContent = sec === 'devices' ? '设备管理' : '实时 MQTT 报文';
    }
    function switchTab(name, el) {
      document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
      document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
      el.classList.add('active');
      document.getElementById('tab-' + name).classList.add('active');
    }
    function renderAttrRows(list, emptyText) {
      if (!list || !list.length) return `<tr><td colspan="3" style="color:#9ca3af">${emptyText}</td></tr>`;
      return list.map(a => `<tr><td class="mono">${a.ts}</td><td><b>${a.key}</b></td><td class="mono">${a.value}</td></tr>`).join('');
    }
    const COLOR_MAP = { red: '红灯 (red)', yellow: '黄灯 (yellow)', green: '绿灯 (green)', off: '已关闭 (off)' };
    let currentToken = 'dxDWsXQER11yppCsVCzm';

    async function copyToken() {
      try {
        await navigator.clipboard.writeText(currentToken);
        alert('已复制访问令牌：' + currentToken);
      } catch {
        prompt('请手动复制访问令牌：', currentToken);
      }
    }
    async function editToken() {
      const next = prompt('请输入新的设备访问令牌 (Access Token)：', currentToken);
      if (!next || !next.trim()) return;
      const res = await fetch('/api/light/token', {
        method: 'POST',
        headers: headers(),
        body: JSON.stringify({ token: next.trim() }),
      });
      if (res.ok) {
        currentToken = next.trim();
        refresh();
      } else {
        alert('修改失败，请检查右上角访问密钥是否正确');
      }
    }

    async function refresh() {
      try {
        const res = await fetch('/api/light/dashboard', { headers: headers() });
        if (res.status === 401) {
          document.getElementById('colorText').textContent = '请在右上角输入访问密钥（如 pxfish）';
          return;
        }
        const d = await res.json();
        if (d.access_token) currentToken = d.access_token;
        document.getElementById('brokerInfo').textContent = `MQTT Broker: ${d.broker} (${d.mqtt_connected ? '运行中' : '未启动'})`;
        const pill = document.getElementById('statusPill');
        pill.textContent = d.active ? '活跃 (Active)' : '不活跃 (Inactive)';
        pill.className = 'pill ' + (d.active ? 'active' : 'inactive');

        const devBody = document.getElementById('deviceTbody');
        if (d.devices && d.devices.length) {
          devBody.innerHTML = d.devices.map(dev => `
            <tr>
              <td><b>LIGHT002</b> <span class="mono">(${dev.client_id})</span></td>
              <td>default</td>
              <td><span class="pill active">活跃</span></td>
              <td class="mono">${dev.addr}</td>
              <td class="mono">${dev.token}</td>
              <td class="mono">${dev.connected_at}</td>
            </tr>
          `).join('');
        } else {
          devBody.innerHTML = `
            <tr>
              <td><b>LIGHT002</b></td>
              <td>default</td>
              <td><span class="pill inactive">不活跃</span></td>
              <td class="mono">-</td>
              <td class="mono">dxDWsXQER11yppCsVCzm</td>
              <td class="mono">等待 ESP32 连接...</td>
            </tr>
          `;
        }

        document.getElementById('colorText').textContent = COLOR_MAP[d.color] || d.color;
        document.getElementById('lampDot').className = 'lamp-dot ' + (d.color || 'off');
        document.getElementById('sharedTbody').innerHTML = renderAttrRows(d.shared_attrs, '暂无共享属性');
        document.getElementById('clientTbody').innerHTML = renderAttrRows(d.client_attrs, '暂无客户端上报属性');
        document.getElementById('telemetryTbody').innerHTML = renderAttrRows(d.telemetry, '暂无遥测数据');

        const logsBody = document.getElementById('logsTbody');
        logsBody.innerHTML = (d.logs && d.logs.length)
          ? d.logs.map(l => `<tr><td class="mono">${l.time}</td><td>${l.direction}</td><td class="mono">${l.client_id}</td><td class="mono">${l.topic}</td><td class="mono">${l.payload}</td></tr>`).join('')
          : '<tr><td colspan="5" style="color:#9ca3af">暂无通信记录</td></tr>';
      } catch (e) {}
    }
    async function setLight(color) {
      await fetch('/api/light/control', { method: 'POST', headers: headers(), body: JSON.stringify({ color }) });
      refresh();
    }
    refresh();
    setInterval(refresh, 2000);
  </script>
</body>
</html>
"""


@router.get("/mqtt", response_class=HTMLResponse)
@router.get("/thingsboard", response_class=HTMLResponse)
@router.get("/api/thingsboard", response_class=HTMLResponse)
async def mqtt_monitor_page():
    return HTML
