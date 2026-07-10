/* Service worker enxuto — app shell offline + assets em cache.
   NUNCA intercepta /api/ nem /events (SSE). */
const VERSION = new URL(self.location).searchParams.get('v') || '1'
const CACHE = 'claude-web-' + VERSION
const SHELL = ['/', '/manifest.webmanifest', '/icon-192.png', '/icon-512.png']

self.addEventListener('install', event => {
  self.skipWaiting()
  event.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL).catch(() => {})))
})

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))
    ).then(() => self.clients.claim())
  )
})

self.addEventListener('fetch', event => {
  const req = event.request
  if (req.method !== 'GET') return

  const url = new URL(req.url)
  // Não tocar em API nem em streams de eventos (SSE)
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/events')) return

  // Navegação (HTML): network-first, cai para o index em cache offline
  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req).catch(() => caches.match('/'))
    )
    return
  }

  // Assets estáticos (nomes hasheados): cache-first
  if (url.pathname.startsWith('/assets/') ||
      /\.(png|svg|ico|webmanifest|css|js|woff2?)$/.test(url.pathname)) {
    event.respondWith(
      caches.match(req).then(cached =>
        cached || fetch(req).then(res => {
          const copy = res.clone()
          caches.open(CACHE).then(c => c.put(req, copy)).catch(() => {})
          return res
        }).catch(() => cached)
      )
    )
  }
})
