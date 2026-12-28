#pragma once
#include <Arduino.h>

// 尝试连接 ThingsBoard MQTT（未配置 host 或 token 则跳过）
void try_mqtt_connect();

// 执行一次 MQTT 连接
void mqtt_connect();

// 将串口收到的数据发布到 ThingsBoard（仅主循环调用）
void mqtt_publish_uplink(const String &line);

// MQTT 状态轮询 + 处理串口上行队列（在 loop 中调用）
void mqtt_loop();
