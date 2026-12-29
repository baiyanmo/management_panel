#include <Arduino.h>
#include <WiFi.h>
#include <DNSServer.h>
#include <WebServer.h>
#include <Preferences.h>
#include <HTTPClient.h>
#include "esp_camera.h"
#include "settings.h"

static WiFiClient wifiClient;
static HTTPClient http;
static Preferences prefs;
static DNSServer dnsServer;
static WebServer portal(80);

static String cfgSsid;
static String cfgPass;
static String cfgKey;

static bool camReady = false;
static bool inApMode = false;
static unsigned long lastPushMs = 0;

static void loadConfig() {
  prefs.begin("camcfg", true);
  cfgSsid = prefs.getString("ssid", WIFI_SSID);
  cfgPass = prefs.getString("pass", WIFI_PASSWORD);
  cfgKey  = prefs.getString("key",  API_ACCESS_KEY);
  prefs.end();
}

static void saveConfig(const String &ssid, const String &pass, const String &key) {
  prefs.begin("camcfg", false);
  prefs.putString("ssid", ssid);
  prefs.putString("pass", pass);
  prefs.putString("key",  key);
  prefs.end();
}

static void startConfigPortal() {
  inApMode = true;
  WiFi.disconnect(true);
  WiFi.mode(WIFI_AP);
  WiFi.softAP(AP_SSID, AP_PASSWORD);
  dnsServer.start(53, "*", WiFi.softAPIP());
  Serial.printf("[AP] 已开启配网热点: %s，请手机连接后自动弹出或访问 http://%s\n",
                AP_SSID, WiFi.softAPIP().toString().c_str());

  portal.on("/", HTTP_GET, []() {
    String html = R"rawliteral(<!DOCTYPE html><html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>大肥鱼摄像头配网</title>
<style>
body{font-family:sans-serif;background:#101424;color:#eef;margin:0;padding:24px;}
.card{max-width:380px;margin:20px auto;background:#1a2038;padding:22px;border-radius:12px;}
h2{margin:0 0 14px;font-size:18px;}
label{display:block;font-size:13px;color:#aab;margin:10px 0 4px;}
input{width:100%;box-sizing:border-box;padding:10px;border-radius:8px;border:1px solid #334;background:#0e1220;color:#fff;font-size:14px;}
button{width:100%;margin-top:16px;padding:11px;border:none;border-radius:8px;background:#4ecdc4;color:#0b1220;font-size:15px;font-weight:700;cursor:pointer;}
</style></head><body><div class="card">
<h2>📷 大肥鱼摄像头配网</h2>
<form method="POST" action="/save">
<label>2.4GHz WiFi 名称</label><input name="ssid" required value=")rawliteral" + cfgSsid + R"rawliteral(">
<label>WiFi 密码</label><input name="pass" type="password" value=")rawliteral" + cfgPass + R"rawliteral(">
<label>API 密钥（可选，与服务器 .env 一致）</label><input name="key" value=")rawliteral" + cfgKey + R"rawliteral(">
<button type="submit">保存并重启连接</button>
</form></div></body></html>)rawliteral";
    portal.send(200, "text/html; charset=utf-8", html);
  });

  portal.on("/save", HTTP_POST, []() {
    String s = portal.arg("ssid");
    String p = portal.arg("pass");
    String k = portal.arg("key");
    s.trim();
    k.trim();
    saveConfig(s, p, k);
    portal.send(200, "text/html; charset=utf-8",
                "<meta charset='utf-8'><h3>✅ 已保存，正在重启连接 WiFi...</h3>");
    delay(1000);
    ESP.restart();
  });

  // Captive Portal：拦截安卓/iOS 联网检测，自动跳转到配网首页
  portal.onNotFound([]() {
    portal.sendHeader("Location", "http://192.168.4.1/", true);
    portal.send(302, "text/plain", "");
  });

  portal.begin();
}

static bool initCamera() {
  camera_config_t config = {};
  config.ledc_channel = CAMERA_CONFIG_LEDC_CHANNEL;
  config.ledc_timer   = CAMERA_CONFIG_LEDC_TIMER;
  config.pin_d0       = CAMERA_CONFIG_PIN_Y2;
  config.pin_d1       = CAMERA_CONFIG_PIN_Y3;
  config.pin_d2       = CAMERA_CONFIG_PIN_Y4;
  config.pin_d3       = CAMERA_CONFIG_PIN_Y5;
  config.pin_d4       = CAMERA_CONFIG_PIN_Y6;
  config.pin_d5       = CAMERA_CONFIG_PIN_Y7;
  config.pin_d6       = CAMERA_CONFIG_PIN_Y8;
  config.pin_d7       = CAMERA_CONFIG_PIN_Y9;
  config.pin_xclk     = CAMERA_CONFIG_PIN_XCLK;
  config.pin_pclk     = CAMERA_CONFIG_PIN_PCLK;
  config.pin_vsync    = CAMERA_CONFIG_PIN_VSYNC;
  config.pin_href     = CAMERA_CONFIG_PIN_HREF;
  config.pin_sccb_sda = CAMERA_CONFIG_PIN_SCCB_SDA;
  config.pin_sccb_scl = CAMERA_CONFIG_PIN_SCCB_SCL;
  config.pin_pwdn     = CAMERA_CONFIG_PIN_PWDN;
  config.pin_reset    = CAMERA_CONFIG_PIN_RESET;
  config.xclk_freq_hz = CAMERA_CONFIG_CLK_FREQ_HZ;
  config.pixel_format = PIXFORMAT_JPEG;
  config.frame_size   = CAM_FRAME_SIZE;
  config.jpeg_quality = CAM_JPEG_QUALITY;
  config.fb_count     = psramFound() ? 2 : 1;
  config.fb_location  = psramFound() ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;
  config.grab_mode    = CAMERA_GRAB_LATEST;

  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.printf("[CAM] 初始化失败: 0x%x\n", err);
    return false;
  }
  Serial.println("[CAM] 初始化成功");
  return true;
}

static bool connectWiFi() {
  if (cfgSsid.length() == 0) return false;
  Serial.printf("[WiFi] 正在连接 %s ...\n", cfgSsid.c_str());
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.begin(cfgSsid.c_str(), cfgPass.c_str());

  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 15000) {
    delay(250);
  }
  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("[WiFi] 已连接，IP: %s\n", WiFi.localIP().toString().c_str());
    return true;
  }
  Serial.println("[WiFi] 连接超时");
  return false;
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n=== 大肥鱼 ESP32-CAM 精简推流启动 ===");

  loadConfig();
  camReady = initCamera();

  if (!connectWiFi()) {
    startConfigPortal();
    return;
  }

  http.setReuse(true);
  http.setTimeout(3000);
}

void loop() {
  if (inApMode) {
    dnsServer.processNextRequest();
    portal.handleClient();
    delay(5);
    return;
  }

  if (WiFi.status() != WL_CONNECTED) {
    if (!connectWiFi()) {
      startConfigPortal();
    }
    return;
  }

  if (!camReady) {
    delay(3000);
    camReady = initCamera();
    return;
  }

  unsigned long now = millis();
  if (now - lastPushMs < PUSH_INTERVAL_MS) {
    delay(5);
    return;
  }
  lastPushMs = now;

  camera_fb_t *fb = esp_camera_fb_get();
  if (!fb) {
    Serial.println("[CAM] 取帧失败");
    return;
  }

  if (http.begin(wifiClient, SERVER_FRAME_URL)) {
    http.addHeader("Content-Type", "image/jpeg");
    if (cfgKey.length() > 0) {
      http.addHeader("X-API-Key", cfgKey);
    }
    int code = http.POST(fb->buf, fb->len);
    if (code == 200) {
      // 必须读空响应体，否则 keep-alive 连接很快会被残留数据堵死导致断连
      http.getString();
    } else {
      Serial.printf("[PUSH] HTTP %d (size=%u)\n", code, (unsigned)fb->len);
      http.end();
      wifiClient.stop();
    }
  } else {
    http.end();
    wifiClient.stop();
  }

  esp_camera_fb_return(fb);
}
