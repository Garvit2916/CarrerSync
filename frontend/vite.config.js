import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const API_TARGET = process.env.VITE_DEV_API_TARGET || 'http://127.0.0.1:8000'

// In development the UI calls relative API paths and Vite proxies them to
// FastAPI. Keeping the browser on a single origin means the HttpOnly session
// cookie is first-party and is sent with every request.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/auth': API_TARGET,
      '/gmail': API_TARGET,
      '/api': API_TARGET,
      '/applications': API_TARGET,
      '/reviews': API_TARGET,
      '/opportunities': API_TARGET,
      '/calendar': API_TARGET,
      '/health': API_TARGET,
    },
  },
})
