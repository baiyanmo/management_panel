#include "globals.h"

// ========================== 全局对象定义 ==========================
Preferences  prefs;
WebServer    web_server(80);
DNSServer    dns_server;
WiFiClient   wifi_client;
PubSubClient mqtt(wifi_client);
QueueHandle_t uplink_queue = nullptr;

State state = State::AP_MODE;
unsigned long sta_start_ms = 0;
unsigned long last_reconnect_ms = 0;

// ========================== WiFi & ThingsBoard 凭据 ==========================
String   saved_ssid      = "";
String   saved_pass      = "";
String   tb_host         = TB_DEFAULT_HOST;
uint16_t tb_port         = TB_DEFAULT_PORT;
String   tb_token        = TB_DEFAULT_TOKEN;
bool     mqtt_configured = false;

// ========================== 凭据存储 ==========================
bool load_creds(String &ssid, String &pass, String &host, uint16_t &port, String &token)
{
  prefs.begin("wifi", true);
  ssid  = prefs.getString("ssid", "");
  pass  = prefs.getString("pass", "");
  host  = prefs.getString("tb_host", TB_DEFAULT_HOST);
  port  = prefs.getUShort("tb_port", TB_DEFAULT_PORT);
  token = prefs.getString("tb_token", TB_DEFAULT_TOKEN);
  prefs.end();
  return ssid.length() > 0;
}

void save_creds(const String &ssid, const String &pass, const String &host, uint16_t port, const String &token)
{
  prefs.begin("wifi", false);
  prefs.putString("ssid", ssid);
  prefs.putString("pass", pass);
  prefs.putString("tb_host", host);
  prefs.putUShort("tb_port", port);
  prefs.putString("tb_token", token);
  prefs.end();
}

void clear_creds()
{
  prefs.begin("wifi", false);
  prefs.clear();
  prefs.end();
}
