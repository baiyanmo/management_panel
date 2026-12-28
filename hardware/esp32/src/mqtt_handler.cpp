#include "globals.h"
#include "mqtt_handler.h"
#include <ArduinoJson.h>
#include <settings.h>

// ========================== MQTT 回调（下行）==========================
static void mqtt_callback(char *topic, byte *payload, unsigned int length)
{
  String raw((char *)payload, length);
  log_i("ThingsBoard ← [%s]: %s", topic, raw.c_str());

  // 解析 ThingsBoard 共享属性 JSON，如 {"color":"blue"}
  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, payload, length);
  if (err)
  {
    log_w("JSON 解析失败: %s，原样转发至 STM32", err.c_str());
    Serial2.println(raw);
    return;
  }

  // 灯光颜色指令：提取纯文本（red / yellow / green / off）发给 STM32，保持兼容
  if (doc["color"].is<const char *>())
  {
    const char *color = doc["color"];
    log_i("STM32 → 下发灯光指令: %s", color);
    Serial2.println(color);
  }

  // 预留：后续电机/窗帘角度指令，如 {"motor":90}
  if (doc["motor"].is<int>())
  {
    int angle = doc["motor"];
    log_i("STM32 → 下发电机角度: %d", angle);
    Serial2.printf("motor=%d\n", angle);
  }
}

// ========================== MQTT 连接 ==========================
void mqtt_connect()
{
  if (!mqtt_configured) return;
  if (mqtt.connected()) return;
  if (state != State::STA_CONNECTED) return;

  log_i("ThingsBoard MQTT 连接 %s:%u  client=%s",
        tb_host.c_str(), tb_port, TB_CLIENT_ID);

  mqtt.setServer(tb_host.c_str(), tb_port);
  mqtt.setCallback(mqtt_callback);
  mqtt.setKeepAlive(TB_MQTT_KEEPALIVE);
  mqtt.setBufferSize(512);

  // ThingsBoard MQTT 认证：Access Token 作为 username，密码为空
  if (mqtt.connect(TB_CLIENT_ID, tb_token.c_str(), nullptr))
  {
    log_i("ThingsBoard MQTT 已连接");
    mqtt.subscribe(TB_ATTR_TOPIC);
    log_i("已订阅共享属性主题: %s", TB_ATTR_TOPIC);
  }
  else
  {
    log_w("ThingsBoard MQTT 连接失败, rc=%d", mqtt.state());
  }
}

// ========================== 尝试连接 ==========================
void try_mqtt_connect()
{
  if (tb_host.length() == 0 || tb_token.length() == 0)
  {
    log_i("ThingsBoard 未配置服务器 IP 或 Token，跳过连接");
    mqtt_configured = false;
    return;
  }
  mqtt_configured = true;
  mqtt_connect();
}

// ========================== 发布上行消息（线程安全，仅主循环调用）==========================
void mqtt_publish_uplink(const String &line)
{
  if (!mqtt.connected())
  {
    log_w("MQTT 未连接，丢弃上报: %s", line.c_str());
    return;
  }

  // 如果 STM32 发来的是 JSON（如传感器遥测 {"temp":25.3,"humi":48}），直接发到遥测主题
  if (line.startsWith("{") && line.endsWith("}"))
  {
    if (mqtt.publish(TB_TELEMETRY_TOPIC, line.c_str()))
      log_i("ThingsBoard → 遥测 [%s]: %s", TB_TELEMETRY_TOPIC, line.c_str());
    else
      log_w("ThingsBoard 遥测发布失败");
    return;
  }

  // 否则按灯光状态字符串（red/green/blue/off）封装为客户端属性上报
  JsonDocument doc;
  doc["color"] = line;
  String out;
  serializeJson(doc, out);

  if (mqtt.publish(TB_ATTR_TOPIC, out.c_str()))
    log_i("ThingsBoard → 客户端属性 [%s]: %s", TB_ATTR_TOPIC, out.c_str());
  else
    log_w("ThingsBoard 属性发布失败");
}

// ========================== 状态轮询 ==========================
void mqtt_loop()
{
  if (mqtt_configured && state == State::STA_CONNECTED)
  {
    if (!mqtt.connected())
    {
      static unsigned long last_retry = 0;
      if (millis() - last_retry > 5000)
      {
        last_retry = millis();
        mqtt_connect();
      }
    }
    mqtt.loop();
  }

  // 从串口队列中取出 STM32 上报的消息，统一在主循环安全发布
  if (uplink_queue != nullptr)
  {
    UplinkMsg msg;
    while (xQueueReceive(uplink_queue, &msg, 0) == pdTRUE)
    {
      mqtt_publish_uplink(String(msg.text));
    }
  }
}
