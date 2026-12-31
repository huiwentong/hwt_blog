import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import published from './cos-media.json' with { type: 'json' }

const mediaUrls = new Map<string, string>(Object.entries(published))
const media = /\.(?:avif|bmp|gif|ico|jpe?g|png|svg|webp|avi|flv|m4v|mkv|mov|mp4|ogv|webm)$/i

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    assetsInlineLimit: path => media.test(path) ? false : undefined,
  },
  experimental: {
    // Only redirect files verified by the COS publisher. New assets work locally until synced.
    renderBuiltUrl(filename) {
      return mediaUrls.get(filename)
    },
  },
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
