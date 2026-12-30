// P10.1 — cliente do Órbita Brain (/api/obrain/*). Todas as chamadas devolvem { ok, status, ...json }.
import { api, apiFetch } from '../../api'

const j = async (r) => { const d = await r.json().catch(() => ({})); return { ok: r.ok && d.ok !== false, status: r.status, ...d } }
const qs = (o) => Object.entries(o || {}).filter(([, v]) => v !== undefined && v !== null && v !== '')
  .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`).join('&')

export const oGet = (path, params, opts) => apiFetch(`/api/obrain/${path}${params ? '?' + qs(params) : ''}`, { timeout: 30000, ...opts }).then(j)
export const oPost = (path, body, timeout = 30000) => api(`/api/obrain/${path}`, body || {}, { noRetry: true, timeout }).then(j)

export const GLOBAL = 'global'

export const KIND_LABEL = {
  fact: 'Fato confirmado', hypothesis: 'Hipótese', decision: 'Decisão', plan: 'Plano', result: 'Resultado relatado', pending: 'Pendência',
  context: 'Contexto informado', preference: 'Preferência', goal: 'Objetivo', activity: 'Atividade',
}
export const STATUS_LABEL = { proposed: 'proposta', active: 'ativo', done: 'concluído', rejected: 'rejeitado', superseded: 'substituído' }
export const PROMPT_STATUS_LABEL = {
  draft: 'rascunho', ready: 'pronto', sent: 'enviado', running: 'em execução', done: 'concluído', failed: 'falhou', cancelled: 'cancelado',
}

export async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true } catch { /* fallback abaixo */ }
  try {
    const ta = document.createElement('textarea')
    ta.value = text; ta.setAttribute('readonly', ''); ta.style.cssText = 'position:fixed;left:-9999px;top:0'
    document.body.appendChild(ta); ta.select()
    const ok = document.execCommand('copy'); document.body.removeChild(ta)
    return !!ok
  } catch { return false }
}

export const fmtDate = (ts) => { try { return new Date(ts * 1000).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) } catch { return '' } }
// P10.1.44 — cabeçalho das respostas: "Hoje, 10:25" / "Ontem, 10:25" / "dd/mm/aaaa, 10:25"; a data completa fica no title
export const fmtFriendly = (ts, now = new Date()) => {
  const d = new Date(ts * 1000)
  if (!ts || Number.isNaN(d.getTime())) return ''
  const y = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1)
  const day = d.toDateString() === now.toDateString() ? 'Hoje' : d.toDateString() === y.toDateString() ? 'Ontem' : d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric' })
  return `${day}, ${d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}`
}
export const fmtFull = (ts) => { try { return ts ? new Date(ts * 1000).toLocaleString('pt-BR', { dateStyle: 'full', timeStyle: 'medium' }) : '' } catch { return '' } }

export const GIT_STATE = {
  clean: ['ob-ok', 'sincronizado'], dirty: ['ob-warn', 'alterações locais'], ahead: ['ob-warn', 'à frente da remota'],
  behind: ['ob-warn', 'atrás da remota'], diverged: ['ob-err', 'divergiu'], no_upstream: ['ob-muted', 'sem upstream'],
}
