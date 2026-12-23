// P10.1.20 (complemento) — instrução de continuidade para uma aba técnica existente: interpretação do bloco do Brain e estado de exibição.
// O estado é DERIVADO de dados reais (registro persistido em prompt_runs kind='followup', evento ao vivo da mensagem, aba); nada é inventado.
import { deriveExecState } from './execState.js'

const HEAD = /^\s*(prompt|execu[cç][aã]o|run)\s*:\s*(.+?)\s*$/i
const RUN_ID = /^run_[0-9a-f]{16}$/

/** Corpo do bloco ```orbita-continuacao``` → { code, runId, text }. Mesmo contrato do servidor (followup.parse_block). */
export function parseFollowupBlock(block) {
  const lines = String(block || '').replace(/\r\n/g, '\n').split('\n')
  let code = null; let runId = null; let i = 0
  while (i < lines.length) {
    if (lines[i].trim() === '---') { i++; break }
    const m = HEAD.exec(lines[i])
    if (!m) break
    if (m[1].toLowerCase() === 'prompt') code = m[2].trim().toUpperCase(); else runId = m[2].trim()
    i++
  }
  return { code, runId: runId && RUN_ID.test(runId) ? runId : null, text: lines.slice(i).join('\n').replace(/^\n+|\n+$/g, '') }
}

export const FU_TEXT = {
  sending: 'Enviando…', sent: 'Enviado — aguardando a resposta', queued: 'Na fila da aba (a aba está ocupada)', running: 'Executando',
  waiting_tool: 'Aguardando ferramenta', waiting_auth: 'Aguardando autorização', interrupting: 'Interrompendo', answered: 'Resposta recebida',
  failed: 'Falha no envio', cancelled: 'Cancelado', unknown: 'Interrompido / desconhecido', lost: 'Conexão perdida — verificando',
}
export const FU_ACTIVE = ['sending', 'sent', 'queued', 'running', 'waiting_tool', 'waiting_auth', 'interrupting', 'lost']

/** Estado de exibição de uma continuação. `run` = registro; `live` = {state} do msg_state (msg_id = id do registro); `tab` = aba (busy, permId). */
export function followupView(run, live, tab) {
  if (!run) return null
  if (run.state === 'failed' || run.state === 'cancelled') return run.state
  if (run.state === 'prepared' || run.state === 'opened') return run.outcome ? 'unknown' : 'sending'
  const s = deriveExecState(run, live, tab)
  if (s === 'completed') return 'answered'
  if (s === 'waiting') return 'queued'
  if (s === 'starting') return 'sent'
  return s
}
export const followupActive = (view) => FU_ACTIVE.includes(view)

/** Retorno da resposta ao Brain (reaproveita o relatório do P10.1.12). */
export function followupReturnText(run) {
  if (!run || !run.outcome) return ''
  const m = { none: 'Sem resposta capturada', available: 'Resposta disponível — envie ao Brain', pending_review: 'Resposta aguardando sua confirmação para ir ao Brain',
    queued: 'Resposta na fila (Brain respondendo)', forwarding: 'Enviando a resposta ao Brain…', forwarded: 'Resposta enviada ao Brain', analyzed: 'Resposta analisada pelo Brain',
    dismissed: 'Resposta dispensada (ainda disponível)', analysis_failed: 'Falha ao analisar a resposta', analysis_cancelled: 'Análise cancelada', analysis_uncertain: 'Resultado da análise incerto' }
  return m[run.report_state || 'none'] || ''
}
