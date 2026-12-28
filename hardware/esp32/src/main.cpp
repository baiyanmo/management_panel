#include <Arduino.h>
#include "globals.h"
#include "wifi_config.h"
#include "mqtt_handler.h"
#include "serial_bridge.h"
#include <settings.h>

#define FORCE_AP_PIN 0  // GPIO0 开机按住清空凭据/恢复出厂

// ========================== setup ==========================
void setup()
{
  Serial.begin(115200);
  delay(300);

  // 1. 串口桥接（连 STM32）+ 创建上行队列
  serial_bridge_setup();

  // 2. GPIO0 按住清空凭据
  pinMode(FORCE_AP_PIN, INPUT_PULLUP);
  if (digitalRead(FORCE_AP_PIN) == LOW)
  {
    log_i("GPIO0 按下，清空凭据");
    clear_creds();
  }

  // 3. 加载凭据，决定启动策略
  if (load_creds(saved_ssid, saved_pass, tb_host, tb_port, tb_token))
  {
    log_i("发现凭据: WiFi=%s  TB=%s:%u", saved_ssid.c_str(), tb_host.c_str(), tb_port);
    start_ap(false); // 即将连接 STA，先不并发扫描
    try_connect_sta_bg(saved_ssid, saved_pass);
  }
  else
  {
    log_i("无 WiFi 凭据，进入 AP 配网模式并自动扫描周围 WiFi");
    start_ap(true);
  }

  // 4. Web 服务器
  web_setup();
  log_i("热点 %s 已就绪: http://192.168.4.1", AP_SSID);
}

// ========================== loop ==========================
void loop()
{
  // WiFi 状态处理与断线自动重连
  if (state == State::STA_CONNECTING)
  {
    if (WiFi.status() == WL_CONNECTED)
      on_sta_connected();
    else if (millis() - sta_start_ms > WIFI_CONNECT_TIMEOUT_MS)
    {
      log_w("连接路由器超时，切回 AP 模式并自动扫描周围 WiFi");
      state = State::AP_MODE;
      last_reconnect_ms = millis();
      trigger_wifi_scan();
    }
  }
  else if (state == State::STA_CONNECTED)
  {
    if (WiFi.status() != WL_CONNECTED)
      on_sta_disconnected();
  }
  else if (state == State::AP_MODE && saved_ssid.length() > 0 && !is_portal_active())
  {
    // 已保存凭据且用户当前不在操作配网页时，定期自动尝试重连路由器
    if (millis() - last_reconnect_ms > WIFI_RECONNECT_INTERVAL_MS)
    {
      try_connect_sta_bg(saved_ssid, saved_pass);
    }
  }

  mqtt_loop();
  web_loop();
}
