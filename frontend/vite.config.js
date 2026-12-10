import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { readFileSync } from 'node:fs'

// Versão do Órbita embutida no front (arquivo VERSION da raiz): o celular compara com a do backend para detectar PWA/cache antigo.
let APP_VERSION = 'dev'
try { APP_VERSION = readFileSync(new URL('../VERSION', import.meta.url), 'utf-8').trim().replace(/^v/, '') || 'dev' } catch { /* sem VERSION */ }

export default defineConfig({
  plugins: [react(), tailwindcss()],
  define: {
    // ID de build para versionar o cache do service worker.
    __BUILD_ID__: JSON.stringify(String(Date.now())),
    __APP_VERSION__: JSON.stringify(APP_VERSION),
  },
  build: {
    outDir: '../static',
    emptyOutDir: true,
    rollupOptions: {
      output: {
        // Separa dependências grandes em chunks próprios: melhora o cache do
        // navegador (o vendor muda pouco) e reduz o bundle principal.
        manualChunks: {
          'react-vendor': ['react', 'react-dom'],
          'markdown': ['react-markdown', 'remark-gfm'],
        },
      },
    },
  },
  server: {
    proxy: {
      '/api': 'http://localhost:8765',
    },
  },
})
