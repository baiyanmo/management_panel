#pragma once

// 启动热点（AP 模式）
void start_ap(bool auto_scan = true);

// 触发一次后台异步扫描周围 WiFi
void trigger_wifi_scan();

// 最近是否有用户在操作配网页面（用于暂停自动重连避免打断扫描）
bool is_portal_active();

// 后台尝试连接路由器
void try_connect_sta_bg(const String &ssid, const String &pass);

// WiFi 连接成功/断开回调
void on_sta_connected();
void on_sta_disconnected();

// Web 服务器路由注册
void web_setup();

// Web 服务器状态轮询（在 loop 中调用）
void web_loop();
