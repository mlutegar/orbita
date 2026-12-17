// P1.4 — estado visual POR JANELA.
// As janelas nativas do Órbita compartilham o mesmo perfil do WebView (mesmo localStorage).
// Para a seleção de projeto/aba, a barra lateral etc. não vazarem de uma janela para outra,
// as chaves "visuais" abaixo ganham o prefixo `w:<id>:` nas janelas SECUNDÁRIAS (?w=<id>).
// A janela principal, o navegador e o celular não têm ?w= e continuam exatamente como antes
// (mesmas chaves, mesmo comportamento). Rascunhos, tema e demais preferências continuam
// compartilhados de propósito (um rascunho vale para a conversa, em qualquer janela).
export const SCOPED_KEYS = ['activeKey', 'tabOrder', 'fileTabs', 'sidebarCollapsed', 'sidebarWidth', 'recentlyClosed']
const ID_RE = /^[A-Za-z0-9_-]{1,24}$/

function resolveId() {
  try {
    const q = new URLSearchParams(location.search).get('w')
    if (q && ID_RE.test(q) && q !== 'main') {
      try { sessionStorage.setItem('orbita_wid', q) } catch {}
      return q
    }
    const s = sessionStorage.getItem('orbita_wid')
    if (s && ID_RE.test(s) && s !== 'main' && !new URLSearchParams(location.search).has('t')) return s
  } catch {}
  return 'main'
}

export const WINDOW_ID = resolveId()
export const IS_SECONDARY = WINDOW_ID !== 'main'
export const scopedKey = k => (IS_SECONDARY && SCOPED_KEYS.includes(k) ? `w:${WINDOW_ID}:${k}` : k)

if (IS_SECONDARY && typeof Storage !== 'undefined' && !Storage.prototype.__orbitaScoped) {
  const P = Storage.prototype
  const g = P.getItem, s = P.setItem, r = P.removeItem
  P.getItem = function (k) { return g.call(this, this === window.localStorage ? scopedKey(k) : k) }
  P.setItem = function (k, v) { return s.call(this, this === window.localStorage ? scopedKey(k) : k, v) }
  P.removeItem = function (k) { return r.call(this, this === window.localStorage ? scopedKey(k) : k) }
  P.__orbitaScoped = true
}

/** Apaga o estado visual de janelas que não existem mais (chamado pela janela principal). */
export function pruneScopedStorage(liveIds) {
  try {
    const live = new Set(liveIds)
    const del = []
    for (let i = 0; i < localStorage.length; i++) {
      const m = /^w:([A-Za-z0-9_-]{1,24}):/.exec(localStorage.key(i) || '')
      if (m && !live.has(m[1])) del.push(localStorage.key(i))
    }
    del.forEach(k => Storage.prototype.removeItem.call(localStorage, k))
  } catch {}
}
