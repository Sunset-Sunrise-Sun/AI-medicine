import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// Local-only setup: the dev server proxies /api to the local FastAPI process.
// In production (after `npm run build`) FastAPI serves dist/ and the same
// relative /api paths keep working, so no API URL is ever hardcoded in the UI.
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
  test: {
    environment: 'jsdom',
    globals: true,
    include: ['tests/**/*.spec.js'],
    setupFiles: ['tests/setup.js'],
  },
})
