import './hotelSidebar.css'
import {
  fetchWeather,
  controlLight,
  fetchLightStatus,
  fetchCameraStatus,
  getCameraStreamUrl,
  type WeatherData,
} from '../api/client'

export interface SidebarCallbacks {
  /** 灯光颜色变化 'red' | 'yellow' | 'green' | 'off' */
  onLightChange: (color: string) => void
  /** 天气数据更新 */
  onWeatherUpdate?: (data: WeatherData) => void
}

export class HotelSidebar {
  readonly element: HTMLDivElement

  private _weatherCity = '邯郸'
  private _refreshTimer: ReturnType<typeof setInterval> | null = null
  private _lightPollTimer: ReturnType<typeof setInterval> | null = null

  // 子元素引用
  private _weatherCityEl!: HTMLElement
  private _weatherTempEl!: HTMLElement
  private _weatherDescEl!: HTMLElement
  private _weatherHumidityEl!: HTMLElement
  private _weatherWindEl!: HTMLElement
  private _lightLabelEl!: HTMLElement
  private _lightBtns!: NodeListOf<HTMLElement>
  private _camDotEl!: HTMLElement
  private _camStatusEl!: HTMLElement
  private _camToggleBtn!: HTMLButtonElement
  private _camViewEl!: HTMLElement
  private _camImgEl!: HTMLImageElement
  private _camExpandBtn!: HTMLButtonElement
  private _camLightboxEl!: HTMLElement
  private _camLightboxImgEl!: HTMLImageElement
  private _camStreaming = false

  // 当前灯光颜色
  private _lightColor: string = 'off'

  constructor(private callbacks: SidebarCallbacks) {
    const el = (this.element = document.createElement('div'))
    el.id = 'hotel-sidebar'
    el.innerHTML = `
      <!-- 天气 -->
      <div class="panel weather-panel">
        <div class="panel-title"> 天气</div>
        <div class="weather-main">
          <div class="weather-temp" id="hs-temp">--°</div>
          <div>
            <div class="weather-desc" id="hs-desc">加载中...</div>
            <div class="weather-city" id="hs-city">📍 邯郸</div>
          </div>
        </div>
        <div class="weather-extra">
          <span>💧 湿度 <b id="hs-humidity">--</b></span>
          <span>🌬 风速 <b id="hs-wind">--</b></span>
        </div>
      </div>

      <!-- 住房 -->
      <div class="panel room-panel">
        <div class="panel-title room-title" id="hs-room-panel-title">C207</div>
        <div class="room-stats">
          <div class="room-stat occupied">
            <div class="stat-dot red"></div>
            <div class="stat-label">已入住</div>
          </div>
          <div class="room-stat available">
            <div class="stat-dot green off"></div>
            <div class="stat-label">未入住</div>
          </div>
          <div class="room-stat cleaning">
            <div class="stat-dot yellow off"></div>
            <div class="stat-label">待打扫</div>
          </div>
        </div>
      </div>

      <!-- 灯光 -->
      <div class="panel light-panel">
        <div class="panel-title">💡 灯光控制</div>
        <div class="light-color-btns" id="hs-light-btns">
          <button class="light-btn" data-color="red">🔴 红灯</button>
          <button class="light-btn" data-color="yellow">🟡 黄灯</button>
          <button class="light-btn" data-color="green">🟢 绿灯</button>
          <button class="light-btn active" data-color="off">⚫ 关灯</button>
        </div>
        <div class="light-label">
          <span id="hs-light-label">⚫ 灯已关闭</span>
        </div>
      </div>

      <!-- 实时视觉 -->
      <div class="panel camera-panel">
        <div class="camera-header">
          <div class="panel-title">📷 实时视觉</div>
          <span class="cam-badge">
            <i class="cam-dot" id="hs-cam-dot"></i>
            <span id="hs-cam-status">未连接</span>
          </span>
        </div>
        <div class="camera-view" id="hs-cam-view" title="点击放大画面">
          <img id="hs-cam-img" alt="ESP32-S3-CAM 画面" />
          <div class="camera-placeholder">点击下方按钮开启预览</div>
        </div>
        <div class="cam-actions">
          <button class="cam-toggle-btn" id="hs-cam-toggle">▶ 开启实时画面</button>
          <button class="cam-expand-btn" id="hs-cam-expand" title="大屏查看">🔍 大屏</button>
        </div>
      </div>

      <!-- 大屏预览弹窗 -->
      <div class="camera-lightbox" id="hs-cam-lightbox">
        <div class="camera-lightbox-box">
          <div class="camera-lightbox-bar">
            <span>📷 ESP32-S3-CAM 实时画面</span>
            <button class="camera-lightbox-close" id="hs-cam-lb-close">✕ 关闭</button>
          </div>
          <img id="hs-cam-lb-img" alt="ESP32-S3-CAM 大屏画面" />
        </div>
      </div>
    `

    // 缓存引用
    this._weatherCityEl = el.querySelector('#hs-city')!
    this._weatherTempEl = el.querySelector('#hs-temp')!
    this._weatherDescEl = el.querySelector('#hs-desc')!
    this._weatherHumidityEl = el.querySelector('#hs-humidity')!
    this._weatherWindEl = el.querySelector('#hs-wind')!
    this._lightBtns = el.querySelectorAll('#hs-light-btns .light-btn')
    this._lightLabelEl = el.querySelector('#hs-light-label')!
    this._camDotEl = el.querySelector('#hs-cam-dot')!
    this._camStatusEl = el.querySelector('#hs-cam-status')!
    this._camToggleBtn = el.querySelector('#hs-cam-toggle')!
    this._camViewEl = el.querySelector('#hs-cam-view')!
    this._camImgEl = el.querySelector('#hs-cam-img')!
    this._camExpandBtn = el.querySelector('#hs-cam-expand')!
    this._camLightboxEl = el.querySelector('#hs-cam-lightbox')!
    this._camLightboxImgEl = el.querySelector('#hs-cam-lb-img')!

    this._bindEvents()
  }

  private _bindEvents() {
    this._lightBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        const color = btn.dataset.color || 'off'
        this.setLightColor(color)
      })
    })
    this._camToggleBtn.addEventListener('click', () => {
      this._toggleCameraStream()
    })
    this._camExpandBtn.addEventListener('click', () => {
      this._openCameraLightbox()
    })
    this._camViewEl.addEventListener('click', () => {
      if (this._camStreaming) this._openCameraLightbox()
    })
    this._camLightboxEl.querySelector('#hs-cam-lb-close')?.addEventListener('click', () => {
      this._closeCameraLightbox()
    })
    this._camLightboxEl.addEventListener('click', (e) => {
      if (e.target === this._camLightboxEl) this._closeCameraLightbox()
    })
  }

  /** 更新按钮 UI 状态 */
  private _updateLightBtns(color: string) {
    this._lightBtns.forEach(b => {
      b.classList.toggle('active', b.dataset.color === color)
    })
    const labels: Record<string, string> = {
      red: '🔴 红灯',
      yellow: '🟡 黄灯',
      green: '🟢 绿灯',
      off: '⚫ 灯已关闭',
    }
    this._lightLabelEl.textContent = labels[color] || '⚫ 灯已关闭'
  }

  /** 同步硬件灯光 */
  private _syncLightToDevice(color: string) {
    controlLight(color).catch(err => {
      console.warn('[sidebar] 灯光控制失败:', err)
    })
  }

  /** 设置灯光颜色 */
  setLightColor(color: string) {
    this._lightColor = color
    this._updateLightBtns(color)
    this._syncLightToDevice(color)
    this.callbacks.onLightChange(color)
  }

  get lightColor() {
    return this._lightColor
  }

  /** 根据后端返回的聊天灯光状态设置颜色（不重复请求） */
  applyLightFromChat(color: string) {
    if (color === this._lightColor) return
    this._lightColor = color
    this._updateLightBtns(color)
    // 不调 _syncLightToDevice，因为 chat 已经发过 ThingsBoard 指令了
  }

  /** 开始加载数据 */
  async loadData() {
    await this._loadWeather()
    // 每 30 分钟刷新天气
    this._refreshTimer = setInterval(() => this._loadWeather(), 30 * 60 * 1000)
    // 每 5 秒轮询灯光状态
    this._pollLightStatus()
    this._lightPollTimer = setInterval(() => this._pollLightStatus(), 5000)
  }

  private async _loadWeather() {
    try {
      const data = await fetchWeather(this._weatherCity)
      this._renderWeather(data)
      this.callbacks.onWeatherUpdate?.(data)
    } catch (err) {
      console.warn('[sidebar] 天气加载失败:', err)
      this._weatherTempEl.textContent = '--°'
      this._weatherDescEl.textContent = '天气不可用'
    }
  }

  private _renderWeather(data: WeatherData) {
    if (data.error) {
      this._weatherTempEl.textContent = '--°'
      this._weatherDescEl.textContent = data.error
      return
    }
    this._weatherCityEl.textContent = `📍 ${data.city}`
    this._weatherTempEl.textContent = `${data.temperature}°`
    this._weatherDescEl.textContent = data.weather_desc
    this._weatherHumidityEl.textContent = `${data.humidity}%`
    this._weatherWindEl.textContent = `${data.wind_speed || '--'}`
  }

  /** 设置天气城市 */
  setWeatherCity(city: string) {
    this._weatherCity = city
    this._loadWeather()
  }

  /** 获取当前天气城市 */
  get weatherCity() {
    return this._weatherCity
  }

  /** 销毁 */
  destroy() {
    if (this._refreshTimer) clearInterval(this._refreshTimer)
    if (this._lightPollTimer) clearInterval(this._lightPollTimer)
  }

  /** 轮询 ThingsBoard 设备灯光状态并同步 UI */
  private async _pollLightStatus() {
    try {
      const data = await fetchLightStatus()
      const color = data.color
      // 只处理已知颜色，unknown 表示无设备数据
      if (color && color !== 'unknown' && color !== this._lightColor) {
        this._lightColor = color
        this._updateLightBtns(color)
        this.callbacks.onLightChange(color)
      }
    } catch (err) {
      console.warn('[sidebar] 灯光状态轮询失败:', err)
    }

    try {
      const cam = await fetchCameraStatus()
      this._camDotEl.classList.toggle('online', cam.online)
      this._camStatusEl.textContent = cam.online ? '在线' : '离线'
    } catch {
      this._camDotEl.classList.remove('online')
      this._camStatusEl.textContent = '未连接'
    }
  }

  private _toggleCameraStream() {
    this._camStreaming = !this._camStreaming
    if (this._camStreaming) {
      this._camImgEl.src = getCameraStreamUrl()
      this._camViewEl.classList.add('active')
      this._camToggleBtn.textContent = '⏹ 暂停画面'
      this._camToggleBtn.classList.add('active')
    } else {
      this._camImgEl.removeAttribute('src')
      this._camViewEl.classList.remove('active')
      this._camToggleBtn.textContent = '▶ 开启实时画面'
      this._camToggleBtn.classList.remove('active')
      this._closeCameraLightbox()
    }
  }

  private _openCameraLightbox() {
    if (!this._camStreaming) {
      this._toggleCameraStream()
    }
    this._camLightboxImgEl.src = this._camImgEl.src || getCameraStreamUrl()
    this._camLightboxEl.classList.add('open')
  }

  private _closeCameraLightbox() {
    this._camLightboxEl.classList.remove('open')
    this._camLightboxImgEl.removeAttribute('src')
  }
}
