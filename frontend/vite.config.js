import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import tailwindcss from '@tailwindcss/vite';

// In dev, /api (REST + WebSocket) is proxied to the FastAPI server so cookies stay same-origin.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      '/api': { target: process.env.API_PROXY || 'http://localhost:5000', changeOrigin: true, ws: true },
    },
  },
})
