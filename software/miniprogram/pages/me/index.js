Page({
  data: {
    version: '1.0.0',
    features: [
      { icon: '🐟', name: '大肥鱼助手', desc: '大肥鱼智能对话' },
      { icon: '🌤', name: '天气查询', desc: '实时天气播报' },
      { icon: '💡', name: '灯光控制', desc: 'ThingsBoard IoT 控制' },
      { icon: '⏰', name: '智能报时', desc: '语音报时提醒' },
    ],
  },

  goLight() {
    wx.navigateTo({ url: '/pages/light/index' });
  },

  goChat() {
    wx.switchTab({ url: '/pages/chat/index' });
  },
});
