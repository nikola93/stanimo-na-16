import tailwindcss from '@tailwindcss/vite'
import vue from '@vitejs/plugin-vue'
import { defineConfig, loadEnv, type Plugin } from 'vite'

/** Keeps the unfinished preview out of search results. */
const noIndex: Plugin = {
  name: 'no-index',
  transformIndexHtml: () => [{ tag: 'meta', attrs: { name: 'robots', content: 'noindex' }, injectTo: 'head' }],
}

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  // API_PROXY_TARGET lets the Docker dev service point at the backend container.
  // VITE_PREVIEW is set for the GitHub Pages build, which has no backend.
  const env = loadEnv(mode, '.', ['API_', 'VITE_'])

  return {
    plugins: [vue(), tailwindcss(), env.VITE_PREVIEW ? noIndex : undefined],
    server: {
      port: 1616,
      // The contacts of the inspections are shared with the backend, see src/content/inspections.ts.
      fs: { allow: ['.', '../backend/reports'] },
      proxy: { '/api': env.API_PROXY_TARGET || 'http://localhost:8016' },
    },
  }
})
