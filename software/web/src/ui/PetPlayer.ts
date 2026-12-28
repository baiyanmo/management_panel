/**
 * 大肥鱼透明 WebM 视频播放器（替代原 Live2D 画布）
 * 直接复用 dsh-pet/assets/webm 下的 VP9-Alpha 透明动画
 */

const WEBM_BASE = '/api/pet-webm/'

const IDLE_CLIPS = [
  '待机呼吸休闲.webm',
  '东张西望.webm',
  '原地漂浮踏步.webm',
  '吃白饭.webm',
]

const CLICK_CLIPS = [
  '可爱宅舞.webm',
  '凭空生花.webm',
  '原地敲击桌面互动.webm',
  '三球抛接.webm',
]

// 将原本的 Live2D 动作/表情名映射到大肥鱼动画
const ACTION_MAP: Record<string, string> = {
  doze: '原地小憩沉眠.webm',
  hair_back2: '凭空生花.webm',
  milk_tea: '吃白饭.webm',
  phone: '原地专心玩魔方.webm',
  star: '可爱宅舞.webm',
  cry: '余额-分文不剩.webm',
  angry: '侧身急躁跑.webm',
  coat: '东张西望.webm',
  black_face: '偷吃零食被抓住.webm',
  black_hair: '优雅女仆舞.webm',
}

// 灯光状态对应的动画
const LIGHT_MAP: Record<string, string> = {
  red: '放孔明灯.webm',
  yellow: '讨糖南瓜灯.webm',
  green: '蝴蝶蜜蜂环绕头顶开花.webm',
  off: '原地小憩沉眠.webm',
}

export class PetPlayer {
  readonly element: HTMLDivElement
  private _video: HTMLVideoElement
  private _scale = 1
  private _isPlayingOneShot = false

  constructor() {
    const wrap = (this.element = document.createElement('div'))
    wrap.style.cssText = `
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      display: flex;
      align-items: center;
      justify-content: center;
      background: transparent;
      overflow: hidden;
      user-select: none;
    `

    const video = (this._video = document.createElement('video'))
    video.autoplay = true
    video.muted = true
    video.playsInline = true
    video.style.cssText = `
      max-width: 90%;
      max-height: 90%;
      object-fit: contain;
      cursor: pointer;
      transition: transform 0.2s ease;
    `
    wrap.appendChild(video)

    // 播放完毕后无缝回到待机循环
    video.addEventListener('ended', () => {
      this._isPlayingOneShot = false
      this._playIdle()
    })

    // 点击大肥鱼触发随机互动动画
    video.addEventListener('click', () => {
      const clip = CLICK_CLIPS[Math.floor(Math.random() * CLICK_CLIPS.length)]
      this.playClip(clip)
    })

    // 滚轮缩放
    wrap.addEventListener(
      'wheel',
      (e) => {
        e.preventDefault()
        const delta = e.deltaY > 0 ? -0.08 : 0.08
        this._scale = Math.max(0.4, Math.min(2.2, this._scale + delta))
        video.style.transform = `scale(${this._scale})`
      },
      { passive: false }
    )

    this._playIdle()
  }

  private _setSrc(filename: string) {
    this._video.src = WEBM_BASE + encodeURIComponent(filename)
    this._video.play().catch(() => {})
  }

  private _playIdle() {
    if (this._isPlayingOneShot) return
    const clip = IDLE_CLIPS[Math.floor(Math.random() * IDLE_CLIPS.length)]
    this._setSrc(clip)
  }

  /** 播放一次指定动画，播完自动回待机 */
  playClip(filename: string) {
    this._isPlayingOneShot = true
    this._setSrc(filename)
  }

  /** 按后端返回的 action / emotion 名称播放对应动画 */
  playAction(name: string) {
    if (!name || name === 'idle') return
    const mapped = ACTION_MAP[name]
    if (mapped) {
      this.playClip(mapped)
    }
  }

  /** 按灯光颜色播放对应动画 */
  playLight(color: string) {
    const mapped = LIGHT_MAP[color]
    if (mapped) {
      this.playClip(mapped)
    }
  }
}
