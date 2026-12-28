#include "globals.h"
#include "wifi_config.h"
#include "mqtt_handler.h"
#include <ArduinoJson.h>
#include <WiFi.h>
#include <ESPmDNS.h>
#include <vector>
#include <algorithm>

// ========================== AP 自动扫描缓存 ==========================
static String cached_scan_json = "[]";
static bool   scan_in_progress = false;
static bool   has_scan_cache   = false;
static unsigned long last_scan_ms = 0;
static unsigned long portal_active_ms = 0;

bool is_portal_active()
{
  return portal_active_ms > 0 && (millis() - portal_active_ms < 60000);
}

struct WifiEntry {
  String ssid;
  int    rssi;
  wifi_auth_mode_t auth;
};

static const char *auth_label(wifi_auth_mode_t m)
{
  switch (m)
  {
    case WIFI_AUTH_OPEN:            return "开放";
    case WIFI_AUTH_WEP:             return "WEP";
    case WIFI_AUTH_WPA_PSK:         return "WPA";
    case WIFI_AUTH_WPA2_PSK:        return "WPA2";
    case WIFI_AUTH_WPA_WPA2_PSK:    return "WPA/WPA2";
    case WIFI_AUTH_WPA2_ENTERPRISE: return "WPA2企业";
    case WIFI_AUTH_WPA3_PSK:        return "WPA3";
    case WIFI_AUTH_WPA2_WPA3_PSK:   return "WPA2/WPA3";
    default:                        return "未知";
  }
}

static const char *signal_bars(int rssi)
{
  if (rssi >= -50) return "====";
  if (rssi >= -60) return "===_";
  if (rssi >= -70) return "==__";
  return "=___";
}

static void start_async_wifi_scan()
{
  if (scan_in_progress) return;
  // STA 正在连接握手时不要并发扫描，避免打断连接
  if (state == State::STA_CONNECTING) return;

  // 在非已连接状态下先释放 STA 占用，避免射频被旧凭据重连锁死导致扫出 0 个 WiFi
  if (state != State::STA_CONNECTED)
  {
    WiFi.disconnect(false);
    delay(20);
  }

  WiFi.scanDelete();
  int16_t res = WiFi.scanNetworks(true, false); // async=true, 不显示隐藏空 SSID
  if (res == WIFI_SCAN_RUNNING)
  {
    scan_in_progress = true;
    last_scan_ms = millis();
    log_i("AP 后台自动扫描周围 2.4GHz WiFi...");
  }
  else
  {
    log_w("启动 WiFi 扫描失败, res=%d", res);
  }
}

void trigger_wifi_scan()
{
  start_async_wifi_scan();
}

static void poll_async_wifi_scan()
{
  if (!scan_in_progress)
  {
    // AP 模式下定期自动刷新周围 WiFi 列表
    if (state == State::AP_MODE && millis() - last_scan_ms > AP_AUTO_SCAN_INTERVAL_MS)
    {
      start_async_wifi_scan();
    }
    return;
  }

  int16_t n = WiFi.scanComplete();
  if (n == WIFI_SCAN_RUNNING) return;

  scan_in_progress = false;
  last_scan_ms = millis();

  if (n < 0)
  {
    log_w("WiFi 扫描未完成/失败: %d", n);
    return;
  }

  // 收集、过滤自身热点、按同 SSID 保留最强信号并按 RSSI 降序排列
  std::vector<WifiEntry> list;
  list.reserve(n);
  for (int i = 0; i < n; i++)
  {
    String ssid = WiFi.SSID(i);
    if (ssid.length() == 0 || ssid == AP_SSID) continue;
    int rssi = WiFi.RSSI(i);
    wifi_auth_mode_t auth = WiFi.encryptionType(i);

    bool merged = false;
    for (auto &item : list)
    {
      if (item.ssid == ssid)
      {
        if (rssi > item.rssi)
        {
          item.rssi = rssi;
          item.auth = auth;
        }
        merged = true;
        break;
      }
    }
    if (!merged) list.push_back({ssid, rssi, auth});
  }
  WiFi.scanDelete();

  std::sort(list.begin(), list.end(), [](const WifiEntry &a, const WifiEntry &b) {
    return a.rssi > b.rssi;
  });

  JsonDocument doc;
  JsonArray arr = doc.to<JsonArray>();
  for (const auto &item : list)
  {
    JsonObject obj = arr.add<JsonObject>();
    obj["ssid"] = item.ssid;
    obj["rssi"] = item.rssi;
    obj["bars"] = signal_bars(item.rssi);
    obj["enc"]  = auth_label(item.auth);
    obj["open"] = (item.auth == WIFI_AUTH_OPEN);
  }

  cached_scan_json = "";
  serializeJson(doc, cached_scan_json);
  has_scan_cache = true;
  log_i("AP 扫描完成，共发现 %u 个可用 WiFi", (unsigned)list.size());
}

// ========================== WiFi 启动 ==========================
void start_ap(bool auto_scan)
{
  log_i("启动热点: %s", AP_SSID);
  WiFi.persistent(false);
  WiFi.setAutoReconnect(false);
  WiFi.mode(WIFI_AP_STA);
  WiFi.softAP(AP_SSID, AP_PASSWORD);
  dns_server.start(53, "*", WiFi.softAPIP());
  log_i("热点地址: http://192.168.4.1");

  // 仅在不立即发起 STA 连接时才启动自动扫描，避免被 WiFi.begin() 打断
  if (auto_scan)
  {
    start_async_wifi_scan();
  }
}

// ========================== STA 连接 ==========================
void try_connect_sta_bg(const String &ssid, const String &pass)
{
  log_i("尝试连接 WiFi: %s", ssid.c_str());
  WiFi.setHostname(HOSTNAME);
  WiFi.begin(ssid.c_str(), pass.c_str());
  state             = State::STA_CONNECTING;
  sta_start_ms      = millis();
  last_reconnect_ms = millis();
}

void on_sta_connected()
{
  state = State::STA_CONNECTED;
  log_i("STA 已连接 IP: %s,  AP 仍在线: %s",
        WiFi.localIP().toString().c_str(),
        WiFi.softAPIP().toString().c_str());
  if (MDNS.begin(HOSTNAME))
  {
    MDNS.addService("http", "tcp", 80);
    log_i("mDNS: http://%s.local", HOSTNAME);
  }
  // STA 通网后立即连接 ThingsBoard MQTT
  try_mqtt_connect();
}

void on_sta_disconnected()
{
  log_w("WiFi 断开，将定期尝试自动重连，热点保持在线");
  state = State::AP_MODE;
  last_reconnect_ms = millis();
  mqtt.disconnect();
  start_async_wifi_scan();
}

// ========================== 扫描 WiFi API ==========================
static void handle_scan()
{
  portal_active_ms = millis();
  bool force_refresh = web_server.hasArg("refresh") && web_server.arg("refresh") == "1";
  if (force_refresh)
  {
    // 如果正在连旧 WiFi，用户手动点扫描时先切回 AP_MODE 释放射频
    if (state == State::STA_CONNECTING)
    {
      state = State::AP_MODE;
    }
    start_async_wifi_scan();
    web_server.send(200, "application/json", "{\"scanning\":true,\"networks\":[]}");
    return;
  }

  if (has_scan_cache)
  {
    String body = "{\"scanning\":";
    body += scan_in_progress ? "true" : "false";
    body += ",\"networks\":";
    body += cached_scan_json;
    body += "}";
    web_server.send(200, "application/json", body);
    return;
  }

  // 尚无缓存时启动异步扫描，前端自动轮询
  start_async_wifi_scan();
  web_server.send(200, "application/json", "{\"scanning\":true,\"networks\":[]}");
}

// ========================== HTML 属性转义 ==========================
static String html_escape(const String &s)
{
  String out = s;
  out.replace("&", "&amp;");
  out.replace("\"", "&quot;");
  out.replace("<", "&lt;");
  out.replace(">", "&gt;");
  return out;
}

// ========================== 配网页面 ==========================
static void handle_ap_root()
{
  portal_active_ms = millis();
  if (!has_scan_cache && !scan_in_progress && state == State::AP_MODE)
  {
    start_async_wifi_scan();
  }
  String html = R"RAW(<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>ESP32 配网</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,sans-serif;background:#1a1a2e;color:#eee;min-height:100vh;display:flex;justify-content:center;align-items:center;padding:16px 0}
.card{background:#16213e;border-radius:16px;padding:28px;max-width:420px;width:92%;box-shadow:0 8px 32px rgba(0,0,0,.3)}
h1{font-size:1.35rem;margin-bottom:6px;color:#4ecca3}
.sub{color:#a0a0b0;font-size:.85rem;margin-bottom:20px}
label{display:block;font-size:.85rem;color:#a0a0b0;margin-bottom:4px;margin-top:14px}
input[type=text],input[type=password],input[type=number]{width:100%;padding:11px;border:1px solid #1f3460;border-radius:8px;background:#0f3460;color:#eee;font-size:.95rem;outline:none}
input:focus{border-color:#4ecca3}
.wifi-list{margin-top:8px;max-height:180px;overflow-y:auto;border:1px solid #1f3460;border-radius:8px;background:#0f3460}
.wifi-item{display:flex;justify-content:space-between;align-items:center;padding:10px 12px;border-bottom:1px solid #16213e;cursor:pointer;font-size:.9rem}
.wifi-item:last-child{border-bottom:none}
.wifi-item:hover,.wifi-item.active{background:#1b3a6e}
.wifi-meta{font-size:.75rem;color:#8fa3bf;white-space:nowrap;margin-left:8px}
.scan-row{display:flex;gap:8px;align-items:center;justify-content:space-between;margin-top:14px}
.scan-row label{margin-top:0}
.btn-scan{padding:6px 12px;border:none;border-radius:6px;background:#0f3460;color:#4ecca3;font-size:.8rem;font-weight:600;cursor:pointer}
.btn-scan:disabled{opacity:.5;cursor:not-allowed}
.scan-status{font-size:.78rem;color:#a0a0b0;margin-top:6px;min-height:1.1em}
.row2{display:flex;gap:10px}
.row2>div:first-child{flex:2}
.row2>div:last-child{flex:1}
button[type=submit]{margin-top:22px;width:100%;padding:13px;border:none;border-radius:8px;background:#e94560;color:#fff;font-size:1.05rem;font-weight:600;cursor:pointer}
.hint{margin-top:12px;font-size:.75rem;color:#7a869a;text-align:center}
</style>
</head>
<body>
<div class="card">
<h1>ESP32 配网</h1>
<div class="sub">选择周围 WiFi 并配置本地 ThingsBoard</div>
<form method="POST" action="/connect" id="form">
<div class="scan-row"><label>周围可用 WiFi（点击选择）</label><button type="button" class="btn-scan" id="btn-scan" onclick="scan(true)">重新扫描</button></div>
<div class="wifi-list" id="wifi-list"><div class="wifi-item" style="color:#8fa3bf">正在加载周围 WiFi...</div></div>
<div class="scan-status" id="status"></div>
<label>WiFi 名称 (SSID)</label>
<input type="text" name="ssid" id="ssid" placeholder="点击上方列表或手动输入" value=")RAW";
  html += html_escape(saved_ssid);
  html += R"RAW(" required>
<label>WiFi 密码</label>
<input type="password" name="pass" id="pass" placeholder="请输入 WiFi 密码">
<div class="row2">
<div><label>ThingsBoard 服务器 IP</label><input type="text" name="tb_host" id="tb_host" placeholder="如 192.168.1.100" value=")RAW";
  html += html_escape(tb_host);
  html += R"RAW("></div>
<div><label>MQTT 端口</label><input type="number" name="tb_port" id="tb_port" value=")RAW";
  html += String(tb_port);
  html += R"RAW("></div>
</div>
<label>ThingsBoard 设备令牌 (Access Token)</label>
<input type="text" name="tb_token" id="tb_token" placeholder="设备凭据 Access Token" value=")RAW";
  html += html_escape(tb_token);
  html += R"RAW(">
<button type="submit">保存并连接</button>
</form>
<div class="hint">配置保存在 ESP32 NVS 中，断电不丢失</div>
</div>
<script>
function $(id){return document.getElementById(id)}
var pollTimer=null;
function renderList(list){
  var box=$('wifi-list');
  if(!list||!list.length){box.innerHTML='<div class="wifi-item" style="color:#8fa3bf">暂未扫描到 WiFi，可点击右上角重新扫描</div>';return}
  box.innerHTML='';
  list.forEach(function(a){
    var d=document.createElement('div');
    d.className='wifi-item'+($('ssid').value===a.ssid?' active':'');
    var n=document.createElement('span');n.textContent=a.ssid;
    var m=document.createElement('span');m.className='wifi-meta';m.textContent=a.bars+' '+a.rssi+'dBm '+a.enc;
    d.appendChild(n);d.appendChild(m);
    d.onclick=function(){
      document.querySelectorAll('.wifi-item').forEach(function(el){el.classList.remove('active')});
      d.classList.add('active');
      $('ssid').value=a.ssid;
      $('pass').placeholder=a.open?'开放网络无需密码':'请输入 WiFi 密码';
      if(a.open)$('pass').value='';
      $('pass').focus();
    };
    box.appendChild(d);
  });
}
function scan(force){
  var b=$('btn-scan'),t=$('status');
  if(pollTimer){clearTimeout(pollTimer);pollTimer=null}
  if(force){b.disabled=true;b.textContent='扫描中...';t.textContent='正在扫描周围 WiFi...'}
  fetch(force?'/scan?refresh=1':'/scan').then(function(r){return r.json()}).then(function(res){
    if(res.networks&&res.networks.length){
      renderList(res.networks);
      t.textContent='已发现 '+res.networks.length+' 个 WiFi'+(res.scanning?'（后台刷新中...）':'');
    }else if(res.scanning){
      t.textContent='正在扫描周围 WiFi...';
    }else{
      renderList([]);
      t.textContent='未发现可用 WiFi';
    }
    if(res.scanning){
      pollTimer=setTimeout(function(){scan(false)},1200);
    }else{
      b.disabled=false;b.textContent='重新扫描';
    }
  }).catch(function(){
    t.textContent='获取 WiFi 列表失败，请重试';
    b.disabled=false;b.textContent='重新扫描';
  });
}
scan(false);
</script>
</body>
</html>)RAW";

  web_server.send(200, "text/html; charset=utf-8", html);
}

// ========================== 提交配网 ==========================
static void handle_connect()
{
  if (!web_server.hasArg("ssid") || web_server.arg("ssid").length() == 0)
  {
    web_server.sendHeader("Location", "/", true);
    web_server.send(302);
    return;
  }

  saved_ssid = web_server.arg("ssid");
  saved_pass = web_server.arg("pass");
  tb_host    = web_server.arg("tb_host");
  tb_host.trim();
  int port_val = web_server.arg("tb_port").toInt();
  tb_port    = (port_val > 0 && port_val <= 65535) ? (uint16_t)port_val : TB_DEFAULT_PORT;
  tb_token   = web_server.arg("tb_token");
  tb_token.trim();

  save_creds(saved_ssid, saved_pass, tb_host, tb_port, tb_token);
  try_connect_sta_bg(saved_ssid, saved_pass);

  web_server.send(200, "text/html; charset=utf-8", R"RAW(<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>连接中</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,sans-serif;background:#1a1a2e;color:#eee;min-height:100vh;display:flex;justify-content:center;align-items:center}
.card{background:#16213e;border-radius:16px;padding:32px;max-width:400px;width:90%;text-align:center;box-shadow:0 8px 32px rgba(0,0,0,.3)}
h1{color:#4ecca3;margin-bottom:16px}
.spinner{display:inline-block;width:40px;height:40px;border:3px solid #1f3460;border-top-color:#4ecca3;border-radius:50%;animation:spin .8s linear infinite;margin-bottom:16px}
@keyframes spin{to{transform:rotate(360deg)}}
p{color:#a0a0b0;margin-bottom:4px}
</style></head>
<body><div class="card">
<h1>连接中...</h1>
<div class="spinner"></div>
<p>正在尝试连接路由器与 ThingsBoard</p>
<p style="font-size:.8rem;color:#666">热点仍在运行，稍后自动刷新状态</p>
</div>
<script>
setInterval(function(){fetch('/').then(function(r){if(!r.url.includes('192.168.4.1'))location.href=r.url})},2000)
</script></body></html>)RAW");
}

// ========================== 状态页面 ==========================
static void handle_sta_root()
{
  String html = R"RAW(<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>ESP32 状态</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,sans-serif;background:#1a1a2e;color:#eee;min-height:100vh;display:flex;justify-content:center;align-items:center}
.card{background:#16213e;border-radius:16px;padding:32px;max-width:420px;width:90%;box-shadow:0 8px 32px rgba(0,0,0,.3)}
h1{font-size:1.3rem;margin-bottom:24px;color:#0f3460;background:#4ecca3;display:inline-block;padding:4px 14px;border-radius:8px}
.row{display:flex;justify-content:space-between;padding:10px 0;border-bottom:1px solid #1f3460;gap:12px}
.lbl{color:#a0a0b0;white-space:nowrap}.val{font-weight:600;text-align:right;word-break:break-all}
.ok{color:#4ecca3}.weak{color:#f0a500}.err{color:#e94560}
.actions{display:flex;gap:10px;margin-top:24px}
.btn{padding:10px 18px;border:none;border-radius:8px;background:#e94560;color:#fff;font-size:.9rem;font-weight:600;cursor:pointer;text-decoration:none}
.btn.warn{background:#f0a500;color:#1a1a2e}
.btn.secondary{background:#0f3460;color:#4ecca3}
.mqtt{display:inline-block;padding:2px 8px;border-radius:4px;font-size:.75rem}
.mqtt.ok{background:#4ecca3;color:#1a1a2e}
.mqtt.err{background:#e94560;color:#fff}
</style>
</head>
<body>
<div class="card">
<h1>ESP32 状态</h1>)RAW";

  int rssi = WiFi.RSSI();
  auto rc = [](int r){ return r>=-60?"ok":(r>=-70?"weak":"err"); };
  auto rt = [](int r)->const char*{
    if(r>=-50)return"优秀";if(r>=-60)return"良好";if(r>=-70)return"一般";if(r>=-80)return"较差";return"很弱";
  };

  html += "<div class='row'><span class='lbl'>状态</span><span class='val ok'>已连接 + 热点在线</span></div>";
  html += "<div class='row'><span class='lbl'>路由器</span><span class='val'>"+html_escape(WiFi.SSID())+"</span></div>";
  html += "<div class='row'><span class='lbl'>信号</span><span class='val "+String(rc(rssi))+"'>"+String(rssi)+" dBm ("+rt(rssi)+")</span></div>";
  html += "<div class='row'><span class='lbl'>路由器 IP</span><span class='val ok'>"+WiFi.localIP().toString()+"</span></div>";
  html += "<div class='row'><span class='lbl'>热点名称</span><span class='val'>"+String(AP_SSID)+" ("+WiFi.softAPIP().toString()+")</span></div>";

  String mqttStatus = mqtt.connected()
    ? "<span class='mqtt ok'>已连接</span>"
    : ((tb_host.length() == 0 || tb_token.length() == 0)
      ? "<span class='mqtt err'>未配置</span>"
      : "<span class='mqtt err'>未连接</span>");
  html += "<div class='row'><span class='lbl'>ThingsBoard</span><span class='val'>"+mqttStatus+"</span></div>";

  if (tb_host.length() > 0)
    html += "<div class='row'><span class='lbl'>服务器地址</span><span class='val ok'>"+html_escape(tb_host)+":"+String(tb_port)+"</span></div>";

  unsigned long sec = millis() / 1000;
  String up;
  if (sec < 60) up = String(sec) + "秒";
  else if (sec < 3600) up = String(sec / 60) + "分" + String(sec % 60) + "秒";
  else up = String(sec / 3600) + "时" + String((sec % 3600) / 60) + "分";
  html += "<div class='row'><span class='lbl'>运行时间</span><span class='val'>"+up+"</span></div>";

  html += R"RAW(
<div class="actions">
<a href="/config" class="btn secondary">修改配置</a>
<form method="POST" action="/reset" style="margin:0"><button type="submit" class="btn warn">重置配网</button></form>
</div>
</div></body></html>)RAW";

  web_server.send(200, "text/html; charset=utf-8", html);
}

// ========================== 重置 ==========================
static void handle_reset()
{
  clear_creds();
  saved_ssid = "";
  saved_pass = "";
  tb_host    = TB_DEFAULT_HOST;
  tb_port    = TB_DEFAULT_PORT;
  tb_token   = TB_DEFAULT_TOKEN;
  mqtt_configured = false;
  mqtt.disconnect();
  WiFi.disconnect(true, true);
  state = State::AP_MODE;
  start_async_wifi_scan();
  web_server.sendHeader("Location", "/", true);
  web_server.send(302);
}

// ========================== 首页分发 ==========================
static void handle_home()
{
  if (state == State::STA_CONNECTED)
    handle_sta_root();
  else
    handle_ap_root();
}

// ========================== 对外接口 ==========================
void web_setup()
{
  web_server.on("/", HTTP_GET, handle_home);
  web_server.on("/config", HTTP_GET, handle_ap_root); // 已联网时也可手动进入修改 TB IP / WiFi
  web_server.on("/connect", HTTP_POST, handle_connect);
  web_server.on("/scan", HTTP_GET, handle_scan);
  web_server.on("/reset", HTTP_POST, handle_reset);
  web_server.onNotFound([]() { web_server.sendHeader("Location", "/", true); web_server.send(302); });
  web_server.begin();
}

void web_loop()
{
  dns_server.processNextRequest();
  web_server.handleClient();
  poll_async_wifi_scan();
}
