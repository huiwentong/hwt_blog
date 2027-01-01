import { defineConfig } from 'vite'
import { createElement } from 'react'
import { renderToString } from 'react-dom/server'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import published from './cos-media.json' with { type: 'json' }

const mediaUrls = new Map<string, string>(Object.entries(published))
const api = 'http://127.0.0.1:8000'
const media = /\.(?:avif|bmp|gif|ico|jpe?g|png|svg|webp|avi|flv|m4v|mkv|mov|mp4|ogv|webm)$/i

export default defineConfig({
  plugins: [react(), tailwindcss(), {
    name: 'blog-documents',
    // Use the same FastAPI pages locally, with Vite's HMR preamble in dev.
    configureServer(server) {
      server.middlewares.use(async (req, res, next) => {
        const path = req.url?.split('?')[0] ?? ''
        if (!/^\/(articles(?:\/.*)?|focus(?:\/archive)?|tools|my|about)?$/.test(path)) return next()
        try {
          const response = await fetch(api + path)
          let html = await response.text()
          const prerender = path === '/' || path === '/focus' || path === '/focus/archive'
          if (response.ok && prerender && html.includes('<div id="root">')) {
            const { default: App } = await server.ssrLoadModule('/src/App.tsx')
            const data = html.match(/<script type="application\/json" id="initial-page">(.*?)<\/script>/s)
            if (data) {
              const initial = JSON.parse(data[1])
              const root = renderToString(createElement(App, { path, initial }))
              html = html.slice(0, html.indexOf('<div id="root">')) +
                `<div id="root" data-${path === '/' ? 'home' : 'focus'}>${root}</div>` + html.slice(data.index)
            }
          }
          res.statusCode = response.status
          res.setHeader('Content-Type', response.headers.get('content-type') || 'text/html')
          res.end(response.ok ? await server.transformIndexHtml(path, html) : html)
        } catch (error) {
          next(error)
        }
      })
    },
  }],
  build: {
    manifest: true,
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
      '/api': { target: api, changeOrigin: true },
      '^/(focus/[0-9]+|robots\\.txt|sitemap\\.xml)(\\?|$)': api,
    },
  },
})
