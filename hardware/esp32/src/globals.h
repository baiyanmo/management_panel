#pragma once

#include <Arduino.h>
#include <Preferences.h>
#include <WebServer.h>
#include <DNSServer.h>
#include <PubSubClient.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <settings.h>

// ========================== 状态机 ==========================
enum class State { STA_CONNECTING, STA_CONNECTED, AP_MODE };

// ========================== 串口上行消息队列结构 ==========================
#define UPLINK_MSG_MAX_LEN 128
struct UplinkMsg {
  char text[UPLINK_MSG_MAX_LEN];
};

// ========================== 全局对象 ==========================
extern Preferences  prefs;
extern WebServer    web_server;
extern DNSServer    dns_server;
extern WiFiClient   wifi_client;
extern PubSubClient mqtt;
extern QueueHandle_t uplink_queue;

extern State state;
extern unsigned long sta_start_ms;
extern unsigned long last_reconnect_ms;

// ========================== WiFi & ThingsBoard 凭据 ==========================
extern String   saved_ssid;
extern String   saved_pass;
extern String   tb_host;
extern uint16_t tb_port;
extern String   tb_token;
extern bool     mqtt_configured;

// ========================== 凭据存储 ==========================
bool load_creds(String &ssid, String &pass, String &host, uint16_t &port, String &token);
void save_creds(const String &ssid, const String &pass, const String &host, uint16_t port, const String &token);
void clear_creds();
