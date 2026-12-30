import { HotelSidebar } from './ui/HotelSidebar'
import { ChatDialog } from './ui/ChatDialog'
import { authHeaders, getApiKey, setApiKey } from './api/client'

void main()

/** 通过后端转发动作/灯光状态给桌面挂件 dsh-pet */
function triggerDesktopPet(payload: { action?: string; light?: string; name?: string }) {
  fetch('/api/pet/action', {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(payload),
  }).catch(() => {})
}

/** 将网页对话回复同步弹出到桌面挂件头顶气泡 */
function broadcastDesktopPet(text: string) {
  fetch('/api/pet/say', {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ text }),
  }).catch(() => {})
}

function setupAuthModal(onUnlocked: () => void) {
  const modal = document.getElementById('auth-modal')!
  const userInput = document.getElementById('auth-user') as HTMLInputElement
  const input = document.getElementById('auth-input') as HTMLInputElement
  const errEl = document.getElementById('auth-err')!
  const submitBtn = document.getElementById('auth-submit')!
  const openBtn = document.getElementById('btn-auth')!

  const openModal = (msg = '') => {
    userInput.value = localStorage.getItem('dafeiyu_user') || ''
    input.value = ''
    errEl.textContent = msg
    modal.classList.add('open')
    setTimeout(() => (userInput.value ? input.focus() : userInput.focus()), 50)
  }

  const verify = async () => {
    const username = userInput.value.trim()
    const password = input.value.trim()
    if (!username || !password) {
      errEl.textContent = '请输入账号和密码'
      return
    }
    errEl.textContent = '登录验证中...'
    try {
      const res = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok || !data.ok) {
        errEl.textContent = data.detail || '账号或密码错误'
        return
      }
      localStorage.setItem('dafeiyu_user', username)
      setApiKey(data.token || password)
      modal.classList.remove('open')
      onUnlocked()
    } catch {
      errEl.textContent = '无法连接后端服务'
    }
  }

  submitBtn.addEventListener('click', () => void verify())
  userInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') input.focus()
  })
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') void verify()
  })
  openBtn.addEventListener('click', () => openModal())
  window.addEventListener('dafeiyu-auth-required', () => {
    if (modal.classList.contains('open')) return
    openModal('请先登录以使用控制功能')
  })
}

async function main() {
  const mainArea = document.getElementById('main-area')!
  const ambientBg = document.getElementById('ambient-bg')!
  const chatStage = document.getElementById('chat-stage')!

  // ---- ThingsBoard Lite 内嵌切换 ----
  const tbBtn = document.getElementById('btn-tb') as HTMLButtonElement | null
  const tbStage = document.getElementById('tb-stage')
  const tbFrame = document.getElementById('tb-frame') as HTMLIFrameElement | null
  if (tbBtn && tbStage && tbFrame) {
    tbBtn.addEventListener('click', () => {
      const opening = !tbStage.classList.contains('open')
      if (opening && !tbFrame.src) {
        tbFrame.src = '/api/thingsboard'
      }
      tbStage.classList.toggle('open', opening)
      tbBtn.classList.toggle('active', opening)
      tbBtn.textContent = opening ? '🐟 返回控制面板' : '📡 ThingsBoard Lite'
    })
  }

  const updateAmbientLight = (color: string) => {
    ambientBg.style.filter = color === 'off' ? 'brightness(0.25)' : 'brightness(1)'
  }

  // ---- 左侧控制栏（天气 / 房间 / 灯光） ----
  const sidebar = new HotelSidebar({
    onLightChange(color) {
      updateAmbientLight(color)
      triggerDesktopPet({ light: color })
    },
  })
  mainArea.insertBefore(sidebar.element, chatStage)
  sidebar.loadData()

  // ---- 右侧聊天对话框 ----
  const chat = new ChatDialog({
    onEmotion(name: string) {
      triggerDesktopPet({ action: name })
    },
    onAction(name: string) {
      triggerDesktopPet({ action: name })
    },
    onWeatherData(data) {
      sidebar.setWeatherCity(data.city)
    },
    onLightState(color: string) {
      sidebar.applyLightFromChat(color)
      updateAmbientLight(color)
      triggerDesktopPet({ light: color })
    },
    onReply(text: string) {
      broadcastDesktopPet(text)
    },
  })
  chatStage.appendChild(chat.element)

  // ---- 访问密码弹窗 ----
  setupAuthModal(() => {
    sidebar.loadData()
  })

  // ---- 桌面挂件聊天记录反向同步到网页对话框 ----
  setupPetChatSync(chat)
}

interface PetChatMsg {
  role?: string
  content?: string
  text?: string
  ts?: number | string
  time?: number | string
}

function setupPetChatSync(chat: ChatDialog) {
  let initialized = false
  const seenKeys = new Set<string>()

  const msgKey = (m: PetChatMsg, idx: number) => {
    const body = (m.content ?? m.text ?? '').trim()
    const ts = m.ts ?? m.time ?? ''
    return `${m.role ?? ''}|${ts}|${body}|${ts ? '' : idx}`
  }

  const poll = async () => {
    try {
      const resp = await fetch('/api/pet/chat-history?rounds=10', { headers: authHeaders() })
      if (!resp.ok) return
      const data = await resp.json()
      if (!data.ok || !Array.isArray(data.messages)) return

      const list: PetChatMsg[] = data.messages
      if (!initialized) {
        list.forEach((m, i) => seenKeys.add(msgKey(m, i)))
        initialized = true
        return
      }

      for (let i = 0; i < list.length; i++) {
        const m = list[i]
        const key = msgKey(m, i)
        if (seenKeys.has(key)) continue
        seenKeys.add(key)

        const content = (m.content ?? m.text ?? '').trim()
        if (!content) continue
        const role: 'user' | 'ai' = m.role === 'user' ? 'user' : 'ai'
        chat.addPetSyncMessage(role, content)
      }
    } catch {
      // 忽略网络抖动
    }
  }

  void poll()
  window.setInterval(poll, 2500)
}
