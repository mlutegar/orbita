// P10.1.20.1 — regras puras da central de orquestração (testáveis sem DOM). O servidor é a autoridade: aqui só se decide o que MOSTRAR e o que a
// central pode disparar sozinha (e só com opção explícita + autorização vigente + não pausado).
export const ACTION_TEXT = { answer: 'Responder ao agente', ask_user: 'Perguntar ao usuário', wait_dependency: 'Aguardar dependência', close: 'Encerrar' }
export const LIFE_LABEL = {
  question: 'Pergunta pendente', running: 'Executando', report_ready: 'Relatório aguardando análise', queued: 'Preparado / na fila', failed: 'Falhou ou cancelado',
  not_run: 'Não executado', done: 'Processo concluído', closed: 'Encerrado (reabrível)', interrupted: 'Interrompido / parado',
}
export const DEP_TEXT = { confirmed: 'dependência confirmada', hypothesis: 'hipótese (não bloqueia)' }

export function autoAllowed(cfg) { return !!(cfg && cfg.auto_answer && cfg.auth_active && !cfg.paused) }

/** Decisões que a central pode aplicar sozinha: proposta + elegível + automação ligada. O servidor revalida tudo de novo. */
export function autoCandidates(inv, decisions) {
  if (!inv || !autoAllowed(inv.cfg)) return []
  const live = new Set((inv.questions || []).filter(q => !q.answered).map(q => q.id))
  return (decisions || []).filter(d => d.status === 'proposed' && d.action === 'answer' && d.auto_eligible && !d.stale && live.has(d.question_id))
}

export function closeCandidates(inv) {
  if (!inv || !(inv.cfg && inv.cfg.auto_close && inv.cfg.auth_active && !inv.cfg.paused)) return []
  return (inv.items || []).filter(i => i.life === 'done' && i.run && !i.run.closed && ['analyzed', 'dismissed'].includes(i.run.report_state))
}

export function groupDecisions(inv) {
  const by = {}
  for (const d of (inv?.decisions || [])) if (d.question_id) by[d.question_id] = d
  return by
}

export function attentionCount(inv) {
  if (!inv) return 0
  return (inv.questions || []).filter(q => !q.answered).length + (inv.items || []).filter(i => i.life === 'report_ready').length
}
