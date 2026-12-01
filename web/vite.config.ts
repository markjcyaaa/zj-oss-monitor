import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// 开发时把 /api 反向代理到本地 FastAPI（127.0.0.1:8000），
// 构建产物由 FastAPI 托管时，前端直接请求同源根路径。
export default defineConfig({
  // 部署子路径由环境变量 VITE_BASE 控制；默认根路径
  base: process.env.VITE_BASE || '/',
  build: { emptyOutDir: true },
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: (p) => p.replace(/^\/api/, ''),
      },
    },
  },
})
