// P10.1.35 — "Enviar ao Brain" a partir da aba técnica: estado compartilhado da janela de envio (um só ponto de entrada para todos os botões).
import { useSyncExternalStore } from 'react'

let cur = null
let seq = 0
const subs = new Set()
const emit = () => subs.forEach(f => f())

/** opts: { tabKey, scope: 'last'|'message'|'selection', msgId?, text? (trecho selecionado) } */
export function openBrainSend(opts) {
  if (!opts || !opts.tabKey) return
  cur = { scope: 'last', ...opts, n: ++seq }
  emit()
}
export function closeBrainSend() { cur = null; emit() }
export const brainSendGet = () => cur
export const useBrainSend = () => useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, brainSendGet)

// ── regras puras (testáveis) ──
export const SCOPE_LABEL = { last: 'Última resposta final', message: 'Esta mensagem', selection: 'Trecho selecionado' }

/** Texto do estado do resultado recebido (sem vínculo). */
export const RECEIVED_STATE = {
  received: 'Aguardando confirmação', forwarding: 'Enviando', forwarded: 'Analisando', analyzed: 'Analisado',
  analysis_failed: 'Falha ao analisar', analysis_cancelled: 'Análise cancelada', analysis_uncertain: 'Resultado da análise incerto', dismissed: 'Dispensado',
}

/** O que o usuário vê depois de enviar (um só lugar para a mensagem, para testar sem interface). */
export function sentMessage(r) {
  if (!r) return ''
  if (r.already_sent && r.in_progress) return 'Este conteúdo já foi enviado e a análise está em andamento. Nada foi duplicado.'
  if (r.linked) {
    const code = r.run?.code || ''
    if (r.partial) return `Trecho vinculado à execução ${code} como relatório PARCIAL. A execução não foi marcada como concluída.`
    if (r.concluded) return `Relatório vinculado à execução ${code}. Estado: Concluído com relatório. Nada foi reexecutado.`
    return `Relatório vinculado à execução ${code}.`
  }
  const nm = r.received?.tab_name || 'a aba'
  return `Enviado ao Brain como “Resultado recebido” (origem: ${nm}). A análise só acontece se você confirmar.`
}

/** Prévia: título curto do destino. */
export function targetText(t) {
  if (!t) return ''
  if (t.kind === 'run') return `Brain do projeto ${t.project_name} · prompt ${t.code}${t.attempt > 1 ? ` (tentativa ${t.attempt})` : ''} · execução vinculada — ${t.state_label}`
  if (t.kind === 'project') return `Brain do projeto ${t.project_name}${t.suggested ? ' (sugerido pela pasta da aba)' : ''}`
  return 'Sem Brain para esta pasta'
}
