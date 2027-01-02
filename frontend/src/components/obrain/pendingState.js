// P10.1.41 — quais prompts entram na faixa "Pendentes" do Brain.
// Entra: prompt sem execução, ou cujas tentativas nunca chegaram a abrir aba/sessão. Quem já foi enviado muda de status (`sent`), então não
// volta a parecer pendente mesmo quando a execução antiga fica fora da lista (limitada) de execuções.
const OPEN_STATUS = ['draft', 'ready', 'failed']
// P10.1.45: falhou antes de começar (mesmo com aba preparada) continua pendente: nada rodou
const opened = (r) => !(r.state === 'failed' && !r.outcome && !r.started_at) && !!(r.tab_key || r.claude_session_id || r.started_at)

/** @returns {{pending: {prompt: object, failed: boolean}[], archived: object[]}} na ordem de `prompts` (número do prompt). */
export function splitPending(prompts, runs) {
  const pending = [], archived = []
  for (const p of prompts || []) {
    if (p.archived) { archived.push(p); continue }
    if (!OPEN_STATUS.includes(p.status)) continue
    const mine = (runs || []).filter(r => r.code === p.code)
    const last = mine[mine.length - 1]
    if (mine.some(opened)) continue
    if (last && (last.closed_at || (last.state === 'prepared' && !last.outcome))) continue      // encerrado pelo usuário / abrindo agora
    const failed = last ? last.state === 'failed' || last.outcome === 'failed' || last.outcome === 'unknown' : p.status === 'failed'
    pending.push({ prompt: p, failed })
  }
  return { pending, archived }
}

// P10.1.46 — continuações na faixa: com destino, não enviada (ou com falha) e com a sessão aberta ou encerrada (P10.1.52: reabre e envia). Dispensada vai para "Arquivados".
/** @param {{key: string, project: string, hasTarget: boolean, unsent: boolean, sessionOpen: boolean, sessionClosed?: boolean}[]} entries */
export function splitFollowups(entries, dismissed, project) {
  const mine = [...entries].filter(e => e.project === project && e.hasTarget && e.unsent)
  return { pending: mine.filter(e => !dismissed.has(e.key) && (e.sessionOpen || e.sessionClosed)), archived: mine.filter(e => dismissed.has(e.key)) }
}
