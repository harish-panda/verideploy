import react from '@vitejs/plugin-react'
import { loadEnv } from 'vite'
import { defineConfig } from 'vitest/config'

export default defineConfig(({ mode }) => {
  const apiTarget = loadEnv(mode, '.', '').VERIDEPLOY_API_TARGET || 'http://127.0.0.1:8000'
  const agentTarget = loadEnv(mode, '.', '').VERIDEPLOY_AGENT_TARGET || 'http://127.0.0.1:8001'
  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: {
        '/api': apiTarget,
        '/health': apiTarget,
        '/agent': {
          target: agentTarget,
          rewrite: (path) => path.replace(/^\/agent/, ''),
        },
      },
    },
    test: {
      environment: 'jsdom',
      setupFiles: './src/test/setup.ts',
      exclude: ['e2e/**', 'node_modules/**', 'dist/**'],
    },
  }
})
