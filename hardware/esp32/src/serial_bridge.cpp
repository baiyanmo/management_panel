#include "globals.h"
#include "serial_bridge.h"
#include <settings.h>

static TaskHandle_t serialTaskHandle = nullptr;

// ========================== 串口任务（Core 1 独立运行）==========================
void serialTask(void *pvParameters)
{
  String line = "";
  unsigned long last_ping_ms = 0;
  while (true)
  {
    // 每 3 秒向 STM32 发送一次心跳 ping，用于确认串口连通
    unsigned long now = millis();
    if (now - last_ping_ms >= 3000)
    {
      last_ping_ms = now;
      Serial2.println("ping");
      log_i("ESP32 → STM32 心跳: ping");
    }

    while (Serial2.available())
    {
      char c = Serial2.read();
      if (c == '\n')
      {
        line.trim();
        if (line.length() > 0)
        {
          if (line == "pong" || line == "hb")
          {
            // 心跳包仅打印日志，不上报 ThingsBoard
            log_i("STM32 ← 心跳正常: %s", line.c_str());
          }
          else
          {
            log_i("STM32 ← 串口: %s", line.c_str());
            bool is_valid_color = (line == "red" || line == "yellow" || line == "green" || line == "off");
            bool is_json = (line.startsWith("{") && line.endsWith("}"));
            if ((is_valid_color || is_json) && uplink_queue != nullptr)
            {
              // 入队交由主循环统一发布到 ThingsBoard，避免跨核并发调用 PubSubClient
              UplinkMsg msg;
              strncpy(msg.text, line.c_str(), UPLINK_MSG_MAX_LEN - 1);
              msg.text[UPLINK_MSG_MAX_LEN - 1] = '\0';
              if (xQueueSend(uplink_queue, &msg, 0) != pdTRUE)
              {
                log_w("上行队列已满，丢弃消息: %s", msg.text);
              }
            }
          }
        }
        line = "";
      }
      else if (c != '\r')
      {
        if (line.length() < UPLINK_MSG_MAX_LEN - 1)
          line += c;
      }
    }
    vTaskDelay(pdMS_TO_TICKS(10));
  }
}

// ========================== 初始化 ==========================
void serial_bridge_setup()
{
  uplink_queue = xQueueCreate(16, sizeof(UplinkMsg));

#if ENABLE_SERIAL_BRIDGE
  Serial2.begin(STM32_BAUD, SERIAL_8N1, STM32_RX_PIN, STM32_TX_PIN);
  xTaskCreatePinnedToCore(
    serialTask,
    "serial",
    4096,
    nullptr,
    1,
    &serialTaskHandle,
    1   // Core 1（避免影响 Core 0 的 WiFi 协议栈）
  );
  log_i("串口桥接已启用: RX=GPIO%d  TX=GPIO%d  baud=%d", STM32_RX_PIN, STM32_TX_PIN, STM32_BAUD);
#else
  log_i("串口桥接已禁用，仅 WiFi + MQTT 模式");
#endif
}
