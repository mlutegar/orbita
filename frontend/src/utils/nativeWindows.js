// P1.4 — janelas nativas do app desktop. Só funciona no PC onde o Órbita roda como app
// (o servidor responde 403/404 para celular, Tailscale e navegador sem janela nativa; aí
// os itens de menu simplesmente não aparecem). Nunca envia URL/caminho: só ids e a chave
// de uma conversa que já existe.
import { T } from '../api'
import { WINDOW_ID, pruneScopedStorage } from './windowScope'

const H = { 'Content-Type': 'application/json' }
const q = () => '?t=' + encodeURIComponent(T)

export async function listWindows() {
  try {
    const r = await fetch('/api/app/windows' + q(), { credentials: 'same-origin' })
    if (!r.ok) return null
    return await r.json()
  } catch { return null }
}

async function post(path, body) {
  try {
    const r = await fetch(path + q(), { method: 'POST', headers: H, body: JSON.stringify(body || {}), credentials: 'same-origin' })
    let j = null
    try { j = await r.json() } catch {}
    return { ok: r.ok && !!j?.ok, status: r.status, ...(j || {}) }
  } catch { return { ok: false, status: 0 } }
}

let reqSeq = 0
const newReq = () => `${Date.now().toString(36)}${(reqSeq++).toString(36)}${Math.random().toString(36).slice(2, 6)}`

/** Nova janela vazia (Ctrl/Cmd+N) ou já na conversa `key` ("abrir"/"mover"). */
export const openWindow = key => post('/api/app/windows/new', key ? { key } : { req_id: newReq() })
export const focusWindow = id => post('/api/app/windows/focus', { id })
export const closeWindow = id => post('/api/app/windows/close', { id })
export const reportWindow = key => post('/api/app/windows/report', { id: WINDOW_ID, key: key || null })
export const setRestoreWindows = restore => post('/api/app/windows/settings', { restore: !!restore })

let availability = null     // memo: o app desktop não muda durante a sessão da página
export function nativeWindowsAvailable() {
  if (!availability) {
    availability = listWindows().then(d => {
      if (d && WINDOW_ID === 'main') pruneScopedStorage((d.windows || []).map(w => w.id))
      return !!d
    })
  }
  return availability
}
