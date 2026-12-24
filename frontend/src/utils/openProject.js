import { api } from '../api'
import { newRequestId, singleFlight } from './tabOrder'
import { diagnoseConnection, VERDICT_TEXT } from './connState'

// P10.1.26.1: sem resposta NÃO quer dizer que a aba não foi criada. A nova tentativa do mesmo pedido repete o request_id (o servidor
// devolve a aba já criada por 5 min), em vez de abrir uma segunda.
const unanswered = new Map()
const UNANSWERED_MS = 240000
const openId = body => JSON.stringify([body.path, body.label || '', body.provider || '', body.group_id || '', !!body.fork])
function requestIdFor(body) {
  if (body.request_id) return body.request_id
  const prev = unanswered.get(openId(body))
  return prev && Date.now() - prev.at < UNANSWERED_MS ? prev.id : newRequestId()
}

/**
 * Devolve a chave da aba aberta (ou true) em caso de sucesso, false se falhou.
 * Abre uma aba (POST /api/open) e NUNCA falha calado: se o servidor recusar
 * (Claude Code não encontrado, pasta não permitida...) mostra o motivo e o próximo passo.
 * Falhas que acontecem depois (Claude sem login, erro do SDK) chegam pelo evento SSE
 * `open_failed` (ver useSSE) e caem no mesmo diálogo.
 */
async function openProjectOnce(dispatch, body) {
  const request_id = requestIdFor(body)
  try {
    const r = await api('/api/open', { ...body, request_id }, { noRetry: true, timeout: 15000 })
    unanswered.delete(openId(body))
    if (r.ok) {
      // Modelo padrão salvo deixou de existir: a aba abriu no fallback — avisa.
      const ok = await r.json().catch(() => ({}))
      if (ok.model_warning) {
        dispatch({ type: 'SET_FLASH', flash: { text: ok.model_warning, kind: 'warn', duration: 8000 } })
      }
      return ok.key || true
    }
    const d = await r.json().catch(() => ({}))
    dispatch({ type: 'SET_OPEN_FAILED', value: {
      code: d.code || 'open_error',
      title: d.title || 'Não foi possível abrir a aba',
      message: d.message || d.error || `O Órbita respondeu com erro (${r.status}).`,
      next_step: d.next_step || 'Abra Configurações > Diagnóstico para ver o que está acontecendo.',
      path: body.path,
    } })
  } catch {
    unanswered.set(openId(body), { id: request_id, at: Date.now() })
    const verdict = await diagnoseConnection()
    dispatch({ type: 'SET_OPEN_FAILED', value: {
      code: 'no_response', title: 'Sem resposta do Órbita',
      message: 'O pedido para abrir a aba ficou sem resposta. ' + VERDICT_TEXT[verdict],
      next_step: 'Se tentar de novo em até 4 minutos, a aba não será duplicada.', path: body.path,
    } })
  }
  return false
}

// P61: duplo clique/duplo toque no mesmo "abrir" (mesmo caminho, nome e grupo) vira UMA chamada em andamento;
// o servidor ainda trata o request_id de forma idempotente (reenvio, reconexão).
const flight = singleFlight(openProjectOnce)
export function openProject(dispatch, body) {
  return flight(openId(body), dispatch, body)
}
