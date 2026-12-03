import { api } from '../api'
import { newRequestId, singleFlight } from './tabOrder'

/**
 * Devolve a chave da aba aberta (ou true) em caso de sucesso, false se falhou.
 * Abre uma aba (POST /api/open) e NUNCA falha calado: se o servidor recusar
 * (Claude Code não encontrado, pasta não permitida...) mostra o motivo e o próximo passo.
 * Falhas que acontecem depois (Claude sem login, erro do SDK) chegam pelo evento SSE
 * `open_failed` (ver useSSE) e caem no mesmo diálogo.
 */
async function openProjectOnce(dispatch, body) {
  try {
    const r = await api('/api/open', { ...body, request_id: body.request_id || newRequestId() }, { noRetry: true, timeout: 15000 })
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
    dispatch({ type: 'SET_OPEN_FAILED', value: {
      code: 'no_response', title: 'Sem resposta do Órbita',
      message: 'Não consegui falar com o Órbita para abrir a aba.',
      next_step: 'Confira se o Órbita está aberto no computador e tente de novo.', path: body.path,
    } })
  }
  return false
}

// P61: duplo clique/duplo toque no mesmo "abrir" (mesmo caminho, nome e grupo) vira UMA chamada em andamento;
// o servidor ainda trata o request_id de forma idempotente (reenvio, reconexão).
const flight = singleFlight(openProjectOnce)
export function openProject(dispatch, body) {
  const id = JSON.stringify([body.path, body.label || '', body.provider || '', body.group_id || '', !!body.fork])
  return flight(id, dispatch, body)
}
