import { defineConfig, loadEnv, type Plugin } from 'vite'
import { spawn, type ChildProcess } from 'node:child_process'
import { existsSync } from 'node:fs'
import path from 'node:path'

/** 随前端 Vite 开发服务器启动/关闭自动拉起与退出 dsh-pet 独立悬浮窗 */
function dshPetPlugin(): Plugin {
  let petProc: ChildProcess | null = null

  const stopPet = () => {
    if (petProc && !petProc.killed) {
      petProc.kill()
      petProc = null
    }
  }

  return {
    name: 'dsh-pet-standalone',
    configureServer(server) {
      const petDir = path.resolve(__dirname, '../../dsh-pet/dsh-pet')
      const standaloneJs = path.join(petDir, 'lib/standalone.js')
      if (!existsSync(standaloneJs)) {
        console.warn('[dsh-pet] 未找到 standalone.js，跳过自动启动:', standaloneJs)
        return
      }

      if (!petProc) {
        petProc = spawn(process.execPath, [standaloneJs], {
          cwd: petDir,
          stdio: 'inherit',
        })
        petProc.on('exit', () => {
          petProc = null
        })
        console.log(`[dsh-pet] 已随前端启动独立悬浮窗 (PID=${petProc.pid})`)
      }

      server.httpServer?.once('close', stopPet)
      process.once('SIGINT', stopPet)
      process.once('SIGTERM', stopPet)
    },
  }
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, __dirname, '')
  const apiKey = env.VITE_API_ACCESS_KEY || ''

  return {
    base: '/web/',
    assetsInclude: ['**/*.zip'],
    plugins: [dshPetPlugin()],
    server: {
      port: 8000,
      host: true,
      watch: { ignored: ['**/airi/**'] },
      proxy: {
        '/api': {
          target: 'http://47.238.126.26:8001',
          changeOrigin: true,
          headers: apiKey ? { 'X-API-Key': apiKey } : undefined,
        },
        '/thingsboard': {
          target: 'http://47.238.126.26:8001',
          changeOrigin: true,
        },
        '/mqtt': {
          target: 'http://47.238.126.26:8001',
          changeOrigin: true,
        },
      },
    },
    optimizeDeps: {
      entries: ['index.html'],
    },
    build: {
      assetsInlineLimit: 0,
    },
  }
})
