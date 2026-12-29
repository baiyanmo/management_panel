#pragma once

// ============================================================
// 1. WiFi 配置（改成你的 2.4GHz WiFi）
// ============================================================
#define WIFI_SSID       "你的WiFi名称"
#define WIFI_PASSWORD   "你的WiFi密码"

// ============================================================
// 2. 大肥鱼云服务器推流地址与密钥
//    API_ACCESS_KEY 与服务器 backend/.env 中的 API_ACCESS_KEY 一致
// ============================================================
#define SERVER_FRAME_URL "http://47.238.126.26:8001/api/camera/frame"
#define API_ACCESS_KEY   ""

// ============================================================
// 3. 画面参数（兼顾流畅度与云服务器带宽）
//    - 分辨率：FRAMESIZE_QVGA (320x240) / FRAMESIZE_CIF (400x296) / FRAMESIZE_VGA (640x480)
//    - JPEG 画质：10~30，数值越大文件越小越流畅（推荐 18）
//    - 推流间隔：250ms ≈ 4 FPS，200ms ≈ 5 FPS，100ms ≈ 10 FPS
// ============================================================
#define CAM_FRAME_SIZE    FRAMESIZE_QVGA
#define CAM_JPEG_QUALITY  18
#define PUSH_INTERVAL_MS  250
