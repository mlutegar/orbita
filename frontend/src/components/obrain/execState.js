// P10.1.12 — estado de exibição de uma execução, DERIVADO do backend (nunca inventado; sem porcentagem de progresso).
// Fontes: desfecho persistido (prompt_runs.outcome), estado ao vivo da mensagem (msg_state/RunTracker, msg_id = id da execução) e a aba.
// "Concluído" = o PROCESSO terminou; sucesso funcional da tarefa é decisão do usuário/Brain (por isso o rótulo "processo concluído").

export const STATE_TEXT = {
  waiting: 'Aguardando', starting: 'Iniciando', running: 'Executando', waiting_tool: 'Aguardando ferramenta', waiting_auth: 'Aguardando autorização',
  interrupting: 'Interrompendo', completed: 'Processo concluído', failed: 'Falhou', cancelled: 'Cancelado', unknown: 'Desconhecido',
  lost: 'Conexão perdida — verificando',
  // P10.1.33 — estados reais do servidor (fonte única)
  interrupted: 'Interrompido · recuperável', stopped: 'Parado', deleted: 'Excluído', prepared: 'Preparado · não enviado',
  waiting_bg: 'Aguardando tarefa em segundo plano',
}
const SERVER_ONLY = ['interrupted', 'stopped', 'deleted']
const LIVE_ACTIVE = ['queued', 'received', 'running', 'compacting', 'waiting_tool']

/** P10.1.33: texto do estado. Se o servidor (`run.real`) concorda com a visão, usa o rótulo dele (ex.: "Concluído com relatório · recuperado…"). */
export function viewText(run, view) {
  const r = run?.real
  if (r && r.label && (r.state === view || (view === 'completed' && r.state === 'completed'))) return r.label
  return STATE_TEXT[view] || view
}
const ACTIVE_STATES = ['waiting', 'starting', 'running', 'waiting_tool', 'waiting_auth', 'waiting_bg', 'interrupting', 'lost']

/** @param run  registro do servidor  @param live  {state} de msgStates (ou null)  @param tab  aba técnica (busy, permId) ou null
 *  @param opts {interrupting:boolean} cancelamento pedido nesta tela */
export function deriveExecState(run, live, tab, opts = {}) {
  if (!run) return 'unknown'
  // P10.1.33: o servidor decide "interrompido/parado/excluído" (sessão existente, sem processo ativo). Atividade AO VIVO nesta tela vence (retomada em curso).
  const rs = run.real?.state
  const liveOn = !!(live && LIVE_ACTIVE.includes(live.state)) || !!tab?.busy
  if (rs && SERVER_ONLY.includes(rs) && !liveOn) return rs
  // P10.1.45: o turno acabou (o evento ao vivo diz 'done'), mas há trabalho pendente — nunca mostrar como concluído
  if (rs === 'waiting_bg' && !run.outcome && !liveOn) return tab?.permId ? 'waiting_auth' : 'waiting_bg'
  if (rs && (SERVER_ONLY.includes(rs) || run.outcome === 'unknown') && liveOn) {          // sessão RETOMADA e ativa: o desfecho 'desconhecido' ainda não foi substituído
    if (tab?.permId) return 'waiting_auth'
    return live?.state === 'queued' ? 'waiting' : live?.state === 'received' ? 'starting' : 'running'
  }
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
  // P10.1.45: execução não enviada nunca aparece como "Iniciando" (mesma fonte do inventário)
  if (run.state === 'prepared' || run.state === 'opened') return tab?.busy ? 'starting' : 'prepared'
  if (rs === 'waiting' && !run.outcome) return 'waiting_auth'
  if (run.state === 'sent') return (tab?.busy || rs === 'running') ? 'running' : 'starting'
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

/** P10.1.45: nunca foi enviada (preparada, ou falhou antes de começar): não há duração. */
export const notSent = (run) => !run?.outcome && !run?.started_at && ['prepared', 'opened', 'failed', 'cancelled'].includes(run?.state)
export const failedBeforeStart = (run) => !!run && !run.outcome && run.state === 'failed'

/** Duração: execução ativa = agora − início; terminada = duration_s gravado. */
export function elapsedOf(run, now) {
  if (!run || notSent(run)) return NaN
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

// ── P10.1.24 — ciclo de vida do PROMPT (central de prompts): derivado do prompt + última execução persistida + estado ao vivo. ──
// Três ideias separadas: conclusão do PROCESSO (outcome), sucesso da TAREFA (decisão humana/Brain: 'analisado' ≠ aprovado) e ENCERRAMENTO pelo usuário (closed_at).
export const LIFE_TEXT = {
  draft: 'Rascunho', sent: 'Enviado', interrupted: 'Interrompido · recuperável', stopped: 'Parado', deleted: 'Excluído', running: 'Executando', waiting_user: 'Aguardando você', report_received: 'Relatório recebido', completed: 'Processo concluído',
  analyzing: 'Analisando', analyzed: 'Analisado', failed: 'Falhou', cancelled: 'Cancelado', closed: 'Encerrado', manual_done: 'Marcado como concluído',
}
export const LIFE_ORDER = ['waiting_user', 'interrupted', 'stopped', 'failed', 'report_received', 'completed', 'analyzing', 'running', 'sent', 'draft', 'manual_done', 'analyzed', 'cancelled', 'closed']
export const LIFE_ATTENTION = ['waiting_user', 'interrupted', 'failed', 'report_received', 'completed']
const ANALYZING = ['queued', 'forwarding', 'forwarded']

/** @returns {{key:string,label:string,view?:string}} — `label` é o texto honesto (ex.: "Falha ao analisar", "Interrompido / desconhecido"). */
export function lifecycleOf(prompt, runs, getLive = () => null, getTab = () => null) {
  const last = (runs || [])[(runs || []).length - 1]
  const r = (key, label) => ({ key, label: label || LIFE_TEXT[key] })
  if (!last) {
    const s = prompt?.status
    if (s === 'sent') return r('sent'); if (s === 'running') return r('running'); if (s === 'failed') return r('failed')
    if (s === 'cancelled') return r('cancelled'); if (s === 'done') return r('manual_done')
    return r('draft')
  }
  if (last.closed_at) return r('closed')
  const view = deriveExecState(last, getLive(last), getTab(last))
  const rs = last.report_state || 'none'
  if (view === 'interrupted' || view === 'stopped') return { ...r(view, viewText(last, view)), view }
  if (view === 'deleted') return { ...r('deleted'), view }
  if (!last.outcome) {
    if (view === 'waiting_auth') return { ...r('waiting_user', 'Aguardando autorização'), view }
    if (view === 'starting' || view === 'waiting') return { ...r('sent'), view }
    if (view === 'prepared') return { ...r('sent', STATE_TEXT.prepared), view }
    if (view === 'failed') return { ...r('failed', viewText(last, view)), view }
    if (view === 'cancelled') return { ...r('cancelled'), view }
    if (view === 'completed') return { ...r('completed'), view }
    if (view === 'unknown') return { ...r('failed', STATE_TEXT.unknown), view }
    return { ...r('running', viewText(last, view)), view }
  }
  if (view === 'failed') return { ...r('failed'), view }
  if (view === 'cancelled') return { ...r('cancelled'), view }
  if (view === 'unknown') return { ...r('failed', STATE_TEXT.unknown), view }
  if (RETRY_STATES.includes(rs)) return { ...r('failed', REPORT_TEXT[rs]), view }
  if (rs === 'pending_review') return { ...r('waiting_user', REPORT_TEXT.pending_review), view }
  if (ANALYZING.includes(rs)) return { ...r('analyzing'), view }
  if (rs === 'analyzed') return { ...r('analyzed'), view }
  if (last.has_report || rs === 'available' || rs === 'dismissed') return { ...r('report_received'), view }
  return { ...r('completed'), view }
}

/** Pendências REAIS (nunca inventadas): só o que os dados mostram. */
export function pendenciesOf(prompt, runs, lf) {
  const out = []
  const last = (runs || [])[(runs || []).length - 1]
  if (lf?.key === 'closed') return out
  if (lf?.view === 'waiting_auth') out.push('Autorização pendente na aba técnica')
  if (last?.report_state === 'pending_review') out.push('Relatório aguarda sua confirmação')
  if (last && RETRY_STATES.includes(last.report_state)) out.push('Análise do relatório precisa ser refeita')
  if (lf?.key === 'interrupted' || lf?.key === 'stopped') out.push(last?.real?.reason || 'Sessão interrompida: retome a sessão ou recupere o relatório')
  else if (last?.outcome === 'failed' || last?.outcome === 'unknown') out.push('Execução sem sucesso confirmado')
  if ((prompt?.pending || '').trim()) out.push('Pendências registradas no prompt')
  return out
}

export const lastRunOf = (runs) => (runs || [])[(runs || []).length - 1] || null
