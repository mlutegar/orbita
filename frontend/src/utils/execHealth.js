// Órbita P1.2 — utilitários puros do monitor de execução (testáveis em Node, sem React).

/** 29040 -> "8h04min"; 125 -> "2min05s"; 40 -> "40s"; null -> "—". */
export function fmtDur(sec) {
  if (sec == null || Number.isNaN(sec)) return '—'
  sec = Math.max(0, Math.floor(sec))
  const h = Math.floor(sec / 3600)
  const m = Math.floor((sec % 3600) / 60)
  if (h) return `${h}h${String(m).padStart(2, '0')}min`
  if (m) return `${m}min${String(sec % 60).padStart(2, '0')}s`
  return `${sec}s`
}

export const CANCEL_STEPS = [
  ['requested', 'Cancelamento solicitado'],
  ['interrupting', 'Solicitando interrupção ao agente'],
  ['waiting', 'Aguardando encerramento'],
  ['unanswered', 'Interrupção não respondida'],
  ['force_available', 'Encerramento forçado disponível'],
  ['cancelled', 'Execução cancelada'],
  ['unknown', 'Cancelada — resultado desconhecido'],
]

export function cancelLabel(state) {
  return (CANCEL_STEPS.find(([s]) => s === state) || [0, state || ''])[1]
}

const HEADLINE = {
  possibly_stuck: 'Possível execução travada',
  process_dead: 'O processo do Claude terminou',
  unknown: 'Estado da execução desconhecido',
  long_running: 'Execução longa em andamento',
}

/** O painel só aparece quando há algo a dizer: cancelamento em curso ou execução que merece atenção. */
export function panelMode(h) {
  if (!h || !h.busy) return h?.cancel && !h.cancel.terminal ? 'cancel' : null
  if (h.cancel && !h.cancel.terminal) return 'cancel'
  if (h.status === 'possibly_stuck' || h.status === 'process_dead' || h.status === 'unknown') return 'attention'
  if (h.status === 'long_running') return 'info'
  return null
}

export function headline(h) {
  return HEADLINE[h?.status] || (h?.cancel && !h.cancel.terminal ? cancelLabel(h.cancel.state) : '')
}

/** Valores do estado REAL, atualizados pelo relógio local entre as consultas ao servidor. */
export function liveValues(h, fetchedAtMs, nowMs) {
  const drift = Math.max(0, (nowMs - fetchedAtMs) / 1000)
  const add = v => (v == null ? null : v + drift)
  return {
    duration: add(h.duration_s), idle: add(h.idle_s),
    cancelSince: h.cancel ? h.cancel.since_s + drift : null,
  }
}
