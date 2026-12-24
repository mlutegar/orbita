// Órbita P1.1 — estado confiável das mensagens enviadas (msg_id estável).
// O backend é a fonte da verdade: este store só guarda o que ele confirmou (ou 'sending' até confirmar).
import { useSyncExternalStore } from 'react'

export const STATE_LABEL = {
  draft: 'Rascunho', sending: 'Enviando…', received: 'Recebido pelo Órbita', queued: 'Na fila',
  running: 'Em execução', waiting_tool: 'Aguardando ferramenta', compacting: 'Compactando contexto',
  done: 'Concluído', failed: 'Falha', cancelled: 'Cancelado',
  disconnected: 'Conexão interrompida', unknown: 'Resultado desconhecido',
}
export const ACTIVE = ['sending', 'received', 'queued', 'running', 'waiting_tool', 'compacting']
export const NEEDS_ATTENTION = ['failed', 'disconnected', 'unknown']
const FINAL = ['done', 'failed', 'cancelled']   // confirmados pelo backend: não voltam a "em andamento"

let items = {}          // msg_id -> { msg_id, key, state, error, ts }
let order = {}          // key -> [msg_id]
let snapshot = { items, order }
const subs = new Set()
function emit() { snapshot = { items, order }; subs.forEach(f => f()) }

export function newMsgId() {
  const r = (globalThis.crypto && crypto.randomUUID) ? crypto.randomUUID() : Math.random().toString(36).slice(2) + Date.now().toString(36)
  return 'm_' + r.replace(/-/g, '').slice(0, 24)
}

export function setMsgState(msg_id, key, state, error, wait) {
  if (!msg_id) return
  const prev = items[msg_id]
  // um estado final confirmado pelo backend não volta a "em andamento" por evento atrasado;
  // 'unknown'/'disconnected' (suposição local) PODEM ser corrigidos por uma confirmação posterior.
  if (prev && FINAL.includes(prev.state) && !FINAL.includes(state)) return
  // P10.1.26: `wait` = motivo da espera ("Na fila" nunca fica mudo); `since` = quando entrou neste estado (para mostrar há quanto tempo).
  const same = prev && prev.state === state
  items = { ...items, [msg_id]: { msg_id, key: key || prev?.key, state, error: error ?? prev?.error ?? '', wait: wait ?? '',
    since: same ? prev.since : Date.now(), ts: Date.now() } }
  const k = key || prev?.key
  if (k && !(order[k] || []).includes(msg_id)) order = { ...order, [k]: [...(order[k] || []), msg_id].slice(-30) }
  emit()
}

export function lastForKey(snap, key) {
  const ids = snap.order[key] || []
  return ids.length ? snap.items[ids[ids.length - 1]] : null
}
export function pendingForKey(key) {
  return (order[key] || []).map(id => items[id]).filter(r => r && ACTIVE.includes(r.state))
}
export function allPending() { return Object.values(items).filter(r => ACTIVE.includes(r.state)) }
export function dismiss(msg_id) {
  if (!items[msg_id]) return
  items = Object.fromEntries(Object.entries(items).filter(([id]) => id !== msg_id))
  order = Object.fromEntries(Object.entries(order).map(([k, v]) => [k, v.filter(i => i !== msg_id)]))
  emit()
}

export function useMsgStates() {
  return useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, () => snapshot)
}

/** Reconcilia com o backend (após reconexão SSE/retorno de suspensão/troca de app).
 *  Execução que o backend não conhece mais -> 'unknown' (NUNCA reenviada sozinha). */
export async function reconcile(fetchRuns) {
  // 'sending' recente tem requisição HTTP em andamento (o próprio retry do api()): reconciliar agora marcaria
  // 'unknown' por engano. Só entram 'sending' antigos, e as que ficaram 'disconnected'.
  const now = Date.now()
  const pend = Object.values(items).filter(r => r && (r.state === 'disconnected' ||
    (ACTIVE.includes(r.state) && (r.state !== 'sending' || now - r.ts > 45000))))
  const keys = [...new Set(pend.map(p => p.key).filter(Boolean))]
  for (const key of keys) {
    let data = null
    try { data = await fetchRuns(key) } catch { data = null }
    if (!data) { pend.filter(p => p.key === key).forEach(p => setMsgState(p.msg_id, key, 'disconnected')); continue }
    const byId = Object.fromEntries((data.runs || []).map(r => [r.msg_id, r]))
    pend.filter(p => p.key === key).forEach(p => {
      const r = byId[p.msg_id]
      setMsgState(p.msg_id, key, r ? r.state : 'unknown', r ? r.error : undefined, r ? r.wait : undefined)
    })
  }
}
