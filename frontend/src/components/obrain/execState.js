// P10.1.12 — estado de exibição de uma execução, DERIVADO do backend (nunca inventado; sem porcentagem de progresso).
// Fontes: desfecho persistido (prompt_runs.outcome), estado ao vivo da mensagem (msg_state/RunTracker, msg_id = id da execução) e a aba.
// "Concluído" = o PROCESSO terminou; sucesso funcional da tarefa é decisão do usuário/Brain (por isso o rótulo "processo concluído").

export const STATE_TEXT = {
  waiting: 'Aguardando', starting: 'Iniciando', running: 'Executando', waiting_tool: 'Aguardando ferramenta', waiting_auth: 'Aguardando autorização',
  interrupting: 'Interrompendo', completed: 'Processo concluído', failed: 'Falhou', cancelled: 'Cancelado', unknown: 'Interrompido / desconhecido',
  lost: 'Conexão perdida — verificando',
}
const ACTIVE_STATES = ['waiting', 'starting', 'running', 'waiting_tool', 'waiting_auth', 'interrupting', 'lost']

/** @param run  registro do servidor  @param live  {state} de msgStates (ou null)  @param tab  aba técnica (busy, permId) ou null
 *  @param opts {interrupting:boolean} cancelamento pedido nesta tela */
export function deriveExecState(run, live, tab, opts = {}) {
  if (!run) return 'unknown'
  if (run.outcome === 'done') return 'completed'
  if (run.outcome === 'failed') return 'failed'
  if (run.outcome === 'cancelled') return 'cancelled'
  if (run.outcome === 'unknown') return 'unknown'
  if (['failed', 'cancelled'].includes(run.state)) return run.state
  // o servidor ainda não gravou o desfecho: o evento ao vivo pode ter chegado primeiro
  const ls = live?.state
  if (ls === 'done') return 'completed'
  if (ls === 'failed' || ls === 'cancelled') return ls
  if (opts.interrupting) return 'interrupting'
  if (tab?.permId) return 'waiting_auth'
  if (ls === 'queued') return 'waiting'
  if (ls === 'waiting_tool') return 'waiting_tool'
  if (ls === 'running' || ls === 'compacting') return 'running'
  if (ls === 'received') return 'starting'
  if (ls === 'disconnected') return 'lost'
  if (ls === 'unknown') return 'unknown'
  if (run.state === 'prepared' || run.state === 'opened') return 'starting'
  if (run.state === 'sent') return tab?.busy ? 'running' : 'starting'
  return 'unknown'
}
export const isActiveState = (s) => ACTIVE_STATES.includes(s)

export const REPORT_TEXT = {
  none: 'Sem relatório', available: 'Relatório disponível', pending_review: 'Aguardando sua confirmação', queued: 'Na fila (Brain respondendo)',
  forwarding: 'Enviando ao Brain…', forwarded: 'Encaminhado ao Brain', analyzed: 'Analisado pelo Brain', dismissed: 'Relatório dispensado (ainda disponível)',
  analysis_failed: 'Falha ao analisar', analysis_cancelled: 'Análise cancelada', analysis_uncertain: 'Resultado da análise incerto',
}
export const RETRY_STATES = ['analysis_failed', 'analysis_cancelled', 'analysis_uncertain']

export function fmtElapsed(sec) {
  if (!Number.isFinite(sec) || sec < 0) return '—'
  const s = Math.floor(sec)
  if (s < 60) return `${s}s`
  const m = Math.floor(s / 60)
  if (m < 60) return `${m}min ${String(s % 60).padStart(2, '0')}s`
  return `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, '0')}min`
}

/** Duração: execução ativa = agora − início; terminada = duration_s gravado. */
export function elapsedOf(run, now) {
  if (!run) return NaN
  if (run.outcome && Number.isFinite(run.duration_s)) return run.duration_s
  const start = run.started_at || run.created_at
  return start ? now / 1000 - start : NaN
}

// ── saída visível do agente (sem raciocínio privado; sem argumentos de ferramenta; sem logs brutos) ──
const FILE_TOOLS = ['Write', 'Edit', 'MultiEdit', 'NotebookEdit', 'Read']
export function baseName(p) { return String(p || '').split(/[\\/]/).filter(Boolean).pop() || '' }

/** Itens da aba que pertencem à execução: depois da mensagem do usuário com msg_id = id da execução, até a próxima mensagem do usuário. */
export function itemsOfRun(items, runId) {
  const arr = items || []
  const start = arr.findIndex(i => i.type === 'user' && i.msg_id === runId)
  if (start < 0) return []
  const out = []
  for (let i = start + 1; i < arr.length; i++) { if (arr[i].type === 'user') break; out.push(arr[i]) }
  return out
}

/** Converte os itens em linhas seguras para o painel. Ferramentas: só nome (+ nome do arquivo); NUNCA comando/argumentos/saída bruta. */
export function visibleEvents(items, limit = 60) {
  const out = []
  for (const it of items || []) {
    if (it.type === 'assistant' && (it.text || '').trim()) out.push({ kind: 'text', text: it.text })
    else if (it.type === 'tool' && it.name) out.push({ kind: 'tool', text: FILE_TOOLS.includes(it.name) && it.file_path ? `${it.name} · ${baseName(it.file_path)}` : it.name })
    else if (it.type === 'error' && it.text) out.push({ kind: 'error', text: String(it.text).slice(0, 300) })
  }
  return out.slice(-limit)
}

export function lastActivity(items) {
  for (let i = (items || []).length - 1; i >= 0; i--) {
    const it = items[i]
    if (it.type === 'tool' && it.name) return `Ferramenta: ${it.name}`
    if (it.type === 'assistant' && (it.text || '').trim()) return 'Resposta do agente'
    if (it.type === 'error') return 'Erro reportado'
  }
  return ''
}
