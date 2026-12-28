#pragma once

// ============================================================
// SoftAP 配网参数
// ESP32 连不上路由器时会自动开这个热点
// ============================================================
#define AP_SSID     "pxfish"         // 热点名称（手机搜这个）
#define AP_PASSWORD nullptr          // 热点密码（nullptr = 开放）

// ============================================================
// WiFi 连接与自动重连参数（毫秒）
// ============================================================
#define WIFI_CONNECT_TIMEOUT_MS    15000  // 单次连路由器超时
#define WIFI_RECONNECT_INTERVAL_MS 10000  // 断线后自动重连间隔
#define AP_AUTO_SCAN_INTERVAL_MS   15000  // AP 模式下后台自动刷新周围 WiFi 间隔

// ============================================================
// mDNS 主机名（STA 模式下可通过 http://esp32-wifi.local 访问）
// ============================================================
#define HOSTNAME "esp32-wifi"

// ============================================================
// ThingsBoard MQTT 默认配置（可在配网页面随时修改并保存到 NVS）
// ============================================================
#define TB_DEFAULT_HOST      "47.238.126.26"         // 云服务器 Mosquitto MQTT 地址（配网页面可随时修改）
#define TB_DEFAULT_PORT      1883                    // ThingsBoard MQTT 端口
#define TB_DEFAULT_TOKEN     "dxDWsXQER11yppCsVCzm"  // LIGHT002 设备 Access Token
#define TB_CLIENT_ID         "esp32-light002"        // MQTT Client ID
#define TB_MQTT_KEEPALIVE    30                      // 心跳间隔（秒）
#define TB_ATTR_TOPIC        "v1/devices/me/attributes"
#define TB_TELEMETRY_TOPIC   "v1/devices/me/telemetry"

// ============================================================
// 串口（连接 STM32）
//
// GPIO16/17 是 PSRAM 引脚，大部分 ESP32 模块不能用作串口！
// 改用 GPIO32(RX)、GPIO33(TX)
//
// 接线：ESP32 GPIO32 → STM32 TX
//        ESP32 GPIO33 → STM32 RX
//        ESP32 GND    ↔ STM32 GND
//
// 如果暂时不接 STM32，把 ENABLE_SERIAL_BRIDGE 改为 0
// ============================================================
#define ENABLE_SERIAL_BRIDGE 1   // 1 = 启用串口桥接，0 = 禁用（没接 STM32 时务必关掉）
#define STM32_BAUD   9600        // 串口波特率
#define STM32_RX_PIN 32          // ESP32 RX2（接 STM32 TX），避免用 16(PSRAM)
#define STM32_TX_PIN 33          // ESP32 TX2（接 STM32 RX），避免用 17(PSRAM)
