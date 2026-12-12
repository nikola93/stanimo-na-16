import tailwindcss from '@tailwindcss/vite'
import vue from '@vitejs/plugin-vue'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  // API_PROXY_TARGET lets the Docker dev service point at the backend container.
  const env = loadEnv(mode, '.', 'API_')

  return {
    plugins: [vue(), tailwindcss()],
    server: {
      port: 1616,
      proxy: { '/api': env.API_PROXY_TARGET || 'http://localhost:8016' },
    },
  }
})
