/**
 * P10.1.26.1 — "sem resposta" tem causas diferentes; aqui a tela descobre QUAL antes de falar com o usuário.
 * Evidências independentes: um ping que só lê memória no servidor e a hora do último evento recebido pela conexão ao vivo.
 */
import { apiFetch } from '../api'

const PING_MS = 4000
const FRESH_MS = 30000          // o servidor manda um evento ao menos a cada 25 s
let lastEventAt = 0
let streamOpen = false

export function noteEvent() { lastEventAt = Date.now(); streamOpen = true }
export function noteStream(open) { streamOpen = open }

/** Decisão pura (testável). ping: 'ok' | 'refused' | 'timeout' */
export function verdictFor(ping, eventAgeMs, open) {
  if (ping === 'ok') return 'online'
  if (ping === 'refused') return 'offline'
  return open && eventAgeMs < FRESH_MS ? 'browser_blocked' : 'no_answer'
}

export const VERDICT_TEXT = {
  online: 'O Órbita está respondendo agora; só este pedido não teve resposta.',
  offline: 'O Órbita não está acessível neste endereço (conexão recusada). Confira se o aplicativo está aberto no computador.',
  browser_blocked: 'O Órbita está ativo (esta janela segue recebendo atualizações), mas o navegador não conseguiu abrir outra conexão. Feche ou recarregue outras janelas do Órbita neste navegador e tente de novo.',
  no_answer: 'O Órbita não respondeu a tempo. Ele pode estar ocupado, ou há muitas janelas do Órbita abertas neste navegador: feche as que não usa e tente de novo.',
}

export async function diagnoseConnection() {
  const t0 = Date.now()
  let ping
  try { ping = (await apiFetch('/api/ping', { timeout: PING_MS })).ok ? 'ok' : 'refused' }
  catch (e) { ping = e?.name === 'AbortError' ? 'timeout' : 'refused' }
  return verdictFor(ping, t0 - lastEventAt, streamOpen)
}
