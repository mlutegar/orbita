// Barra de status do iPhone/Android coerente com o tema (P38).
// theme-color pinta a barra do navegador/Android; no PWA do iOS o estilo da barra
// (apple-mobile-web-app-status-bar-style) é lido na abertura: "black-translucent" = texto
// branco (tema escuro) e "default" = texto preto (tema claro). O mesmo ajuste roda no
// <head> (index.html) antes da 1ª pintura, a partir do tema salvo.
export const STATUS_BAR = {
  dark:  { color: '#09090b', style: 'black-translucent' },
  light: { color: '#f0f2f8', style: 'default' },
}

export function statusBarFor(theme) {
  return STATUS_BAR[theme === 'light' ? 'light' : 'dark']
}

export function syncStatusBar(theme, doc = (typeof document !== 'undefined' ? document : null)) {
  if (!doc) return
  const sb = statusBarFor(theme)
  const set = (name, value) => {
    let m = doc.querySelector(`meta[name="${name}"]`)
    if (!m) { m = doc.createElement('meta'); m.setAttribute('name', name); doc.head.appendChild(m) }
    m.setAttribute('content', value)
  }
  set('theme-color', sb.color)
  set('apple-mobile-web-app-status-bar-style', sb.style)
}
