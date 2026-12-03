// Token: vem da query (?t=) e é armazenado como cookie HttpOnly pelo backend ao
// autenticar. O localStorage NÃO é mais usado para persistir o token (risco de XSS).
// Para compatibilidade, ainda lemos o localStorage legado e o migramos para cookie
// na primeira abertura, mas deixamos de gravar lá.
function resolveToken() {
  const fromQuery = new URLSearchParams(location.search).get('t')
  try {
    if (fromQuery) {
      // Não grava mais no localStorage — o backend já seta o cookie HttpOnly
      // Limpa eventual token legado que ainda esteja armazenado
      localStorage.removeItem('cw_token')
      return fromQuery
    }
    // Lê token legado do localStorage (migration path) e o limpa após usar
    const legacy = localStorage.getItem('cw_token')
    if (legacy) {
      localStorage.removeItem('cw_token')
      return legacy
    }
    return ''
  } catch {
    return fromQuery || ''
  }
}

import { isAuthPath, notifyUnauthorized } from './utils/authEvents'

const T = resolveToken()

export { T }

const DEFAULT_TIMEOUT_MS = 8000
const DEFAULT_RETRIES    = 2
const RETRY_DELAY_MS     = 1500

/**
 * api(path, body, opts?)
 *
 * opts:
 *   timeout  — ms até abortar a requisição (padrão 8000). 0 = sem timeout.
 *   retries  — tentativas extras em caso de falha (padrão 2). Total = retries + 1.
 *   noRetry  — true = sem retentativas (ex.: permissões que não devem disparar 2x).
 *   signal   — AbortSignal externo (ex.: do componente que desmontou).
 */
export function api(path, body, opts = {}) {
  const {
    timeout = DEFAULT_TIMEOUT_MS,
    retries = DEFAULT_RETRIES,
    noRetry = false,
    signal  = null,
  } = opts

  const maxAttempts = noRetry ? 1 : retries + 1

  async function attempt(n) {
    const ac = new AbortController()

    // Propaga cancelamento externo
    function onExternal() { ac.abort() }
    signal?.addEventListener('abort', onExternal)

    const tid = timeout > 0 ? setTimeout(() => ac.abort(), timeout) : null

    try {
      const res = await fetch(path + '?t=' + encodeURIComponent(T), {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify(body || {}),
        signal:  ac.signal,
      })
      if (res.status === 401 && !isAuthPath(path)) notifyUnauthorized()   // P54: sessão perdida -> login 1x
      return res
    } catch (err) {
      // Não retenta se foi o caller que cancelou
      if (signal?.aborted) throw err

      if (n < maxAttempts - 1) {
        await new Promise(r => setTimeout(r, RETRY_DELAY_MS))
        return attempt(n + 1)
      }
      throw err
    } finally {
      if (tid) clearTimeout(tid)
      signal?.removeEventListener('abort', onExternal)
    }
  }

  return attempt(0)
}

/**
 * apiFetch(path, opts?)
 * GET com timeout. opts aceita as mesmas opções de api().
 */
export function apiFetch(path, opts = {}) {
  const { timeout = DEFAULT_TIMEOUT_MS, signal = null } = opts

  const ac = new AbortController()
  function onExternal() { ac.abort() }
  signal?.addEventListener('abort', onExternal)

  const tid = timeout > 0 ? setTimeout(() => ac.abort(), timeout) : null

  const sep = path.includes('?') ? '&' : '?'
  return fetch(path + sep + 't=' + encodeURIComponent(T), { signal: ac.signal })
    .then(res => {
      if (res.status === 401 && !isAuthPath(path)) notifyUnauthorized()   // P54
      return res
    })
    .finally(() => {
      if (tid) clearTimeout(tid)
      signal?.removeEventListener('abort', onExternal)
    })
}

/** Formata um valor monetário em dólares com 4 casas decimais. */
export function formatCost(value) {
  return '$' + Number(value || 0).toFixed(4)
}

/**
 * Rotas da API — fonte única de verdade.
 * Evita strings mágicas espalhadas pelo código e facilita renomear endpoints.
 */
export const ROUTES = {
  // Autenticação
  authMe:        '/api/auth/me',
  authLogin:     '/api/auth/login',
  authLogout:    '/api/auth/logout',
  authRegister:  '/api/auth/register',
  // Chat
  send:          '/api/send',
  history:       '/api/history',
  queueAdd:      '/api/queue/add',
  queueRemove:   '/api/queue/remove',
  queueReorder:  '/api/queue/reorder',
  queueClear:    '/api/queue/clear',
  queueMigrate:  '/api/queue/migrate',
  queueSend:     '/api/queue/send',
  upload:        '/api/upload',
  attachmentView:   '/api/attachment_view',
  attachmentReveal: '/api/attachment_reveal',
  attachmentsUsage: '/api/attachments_usage',
  attachmentsClear: '/api/attachments_clear',
  interrupt:     '/api/interrupt',
  clearChat:     '/api/clear',
  export:        '/api/export',
  plan:          '/api/plan',
  // Sessões / histórico
  sessionList:   '/api/sessions',
  sessionLoad:   '/api/session/load',
  sessionDelete: '/api/session/delete',
  promptHistory: '/api/prompt-history',
  // Terminal
  termRun:       '/api/term/run',
  termKill:      '/api/term/kill',
  termOutput:    '/api/term/output',
  termHistory:   '/api/term/history',
  termPushHist:  '/api/term/history/push',
  // Projeto
  projectNotes:  '/api/project-notes',
  projectPorts:  '/api/project-ports',
  // Sistema
  ports:         '/api/ports',
  portKill:      '/api/port/kill',
  usage:         '/api/usage',
  config:        '/api/config',
  files:         '/api/files',
  fileDownload:  '/api/file-download',
  // Pipeline
  pipelineRun:   '/api/pipeline/run',
  pipelineStop:  '/api/pipeline/stop',
  pipelineStatus:'/api/pipeline/status',
}

