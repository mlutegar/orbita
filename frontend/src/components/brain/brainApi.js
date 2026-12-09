// Brain-P2 — chamadas ao backend do Brain Connect e utilitários de abertura/cópia.
import { api, apiFetch } from '../../api'

const j = async (r) => { const d = await r.json().catch(() => ({})); return { ok: r.ok, status: r.status, ...d } }

export const brainGetConfig = (path) => apiFetch(`/api/brain-connect?path=${encodeURIComponent(path)}`).then(j)
export const brainSave = (body) => api('/api/brain-connect', body, { noRetry: true }).then(j)
export const brainRemove = (path) => api('/api/brain-connect/remove', { path }, { noRetry: true }).then(j)
export const brainAnalyze = (path, text) => api('/api/brain-connect/analyze', { path, text }, { noRetry: true, timeout: 20000 }).then(j)
export const brainConfirmImport = (body) => api('/api/brain-connect/confirm-import', { ...body, confirmed: true }, { noRetry: true, timeout: 20000 }).then(j)
export const brainReport = (key, mode, n) =>
  apiFetch(`/api/brain-connect/report?key=${encodeURIComponent(key)}&mode=${mode}&n=${n || 5}`, { timeout: 20000 }).then(j)
export const brainReportSent = (body) => api('/api/brain-connect/report-sent', body, { noRetry: true, timeout: 20000 }).then(j)
export const brainLinks = (path) => apiFetch(`/api/brain-connect/links?path=${encodeURIComponent(path)}`).then(j)

export const newImportId = () =>
  'imp-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10)

/** Validação leve só para dar retorno imediato; o servidor continua sendo a autoridade. */
export function quickCheckUrl(raw) {
  const s = String(raw || '').trim()
  if (!s) return ''
  let u
  try { u = new URL(s) } catch { return 'URL inválida.' }
  if (u.protocol !== 'https:') return 'Use uma URL https:// do ChatGPT.'
  if (!['chatgpt.com', 'www.chatgpt.com', 'chat.openai.com'].includes(u.hostname.toLowerCase())) return 'A URL precisa ser de chatgpt.com.'
  if (!/\/c\/[0-9a-f-]{36}\/?$/i.test(u.pathname)) return 'Use o link de uma conversa (…/c/<id>).'
  return ''
}

/**
 * Abre a conversa do Brain. Sempre com noopener+noreferrer: o ChatGPT nunca recebe referência à janela do Órbita.
 * pref 'window' = janela própria (nome por projeto: o navegador reaproveita a mesma, quando permitir);
 * pref 'tab' = nova aba. Sem URL: false.
 */
export function openBrain(url, pref, fp) {
  if (!url) return false
  const target = pref === 'tab' ? '_blank' : `orbita-brain-${fp || 'x'}`
  const features = pref === 'tab' ? 'noopener,noreferrer' : 'popup=yes,width=560,height=860,noopener,noreferrer'
  const w = window.open(url, target, features)
  // Com noopener o retorno é sempre null: não dá para distinguir pop-up bloqueado, então a UI sempre mostra o link de apoio.
  void w
  return true
}

/** Copia por ação explícita do usuário (chamar só dentro de um clique). Retorna true/false. */
export async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true } catch { /* tenta o fallback */ }
  try {
    const ta = document.createElement('textarea')
    ta.value = text; ta.setAttribute('readonly', ''); ta.style.cssText = 'position:fixed;left:-9999px;top:0'
    document.body.appendChild(ta); ta.select()
    const ok = document.execCommand('copy'); document.body.removeChild(ta)
    return !!ok
  } catch { return false }
}

/**
 * Copia um texto que ainda será obtido (fetch) mantendo a ação do usuário válida: ClipboardItem aceita uma Promise
 * (Chrome/Safari), então a escrita é iniciada dentro do clique e o texto chega depois.
 */
export async function copyTextAsync(promise) {
  try {
    if (window.ClipboardItem && navigator.clipboard?.write) {
      await navigator.clipboard.write([new window.ClipboardItem({ 'text/plain': promise.then(t => new Blob([t], { type: 'text/plain' })) })])
      return { ok: true }
    }
  } catch { /* cai no plano B */ }
  try { const t = await promise; return { ok: await copyText(t), text: t } } catch { return { ok: false, error: true } }
}

/** Insere texto como RASCUNHO na sessão `key` (o InputBar acrescenta, nunca envia nem sobrescreve). */
export const insertDraft = (key, text) => window.dispatchEvent(new CustomEvent('orbita-draft-insert', { detail: { key, text } }))

/** Leitura da área de transferência SOMENTE a partir de um clique explícito. */
export async function readClipboardOnClick() {
  if (!navigator.clipboard?.readText) return { ok: false, error: 'Este navegador não permite colar por botão. Use Ctrl+V / Cmd+V na caixa.' }
  try { return { ok: true, text: await navigator.clipboard.readText() } }
  catch { return { ok: false, error: 'O navegador não liberou a área de transferência. Use Ctrl+V / Cmd+V na caixa.' } }
}

export const fmtChars = (n) => Number(n || 0).toLocaleString('pt-BR')
