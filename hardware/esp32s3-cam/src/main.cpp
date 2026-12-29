#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include "esp_camera.h"
#include "settings.h"

static WiFiClient wifiClient;
static HTTPClient http;
static bool camReady = false;
static unsigned long lastPushMs = 0;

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
  Serial.println("[CAM] 初始化成功 (PSRAM 双缓冲)");
  return true;
}

static void ensureWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;
  Serial.printf("[WiFi] 正在连接 %s ...\n", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);  // 关闭 WiFi 省电，显著降低推流延迟
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 15000) {
    delay(250);
  }
  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("[WiFi] 已连接，IP: %s\n", WiFi.localIP().toString().c_str());
  } else {
    Serial.println("[WiFi] 连接超时，稍后重试");
  }
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n=== 大肥鱼 ESP32-S3-CAM 精简推流启动 ===");

  camReady = initCamera();
  ensureWiFi();

  http.setReuse(true);  // 复用 HTTP 长连接，减少握手耗时
  http.setTimeout(3000);
}

void loop() {
  if (!camReady) {
    delay(3000);
    camReady = initCamera();
    return;
  }

  ensureWiFi();
  if (WiFi.status() != WL_CONNECTED) {
    delay(1000);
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
    if (strlen(API_ACCESS_KEY) > 0) {
      http.addHeader("X-API-Key", API_ACCESS_KEY);
    }
    int code = http.POST(fb->buf, fb->len);
    if (code != 200) {
      Serial.printf("[PUSH] HTTP %d (size=%u)\n", code, (unsigned)fb->len);
      http.end();
    }
  }

  esp_camera_fb_return(fb);
}
