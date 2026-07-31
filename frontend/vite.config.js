import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  define: {
    // ID de build para versionar o cache do service worker.
    __BUILD_ID__: JSON.stringify(String(Date.now())),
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
