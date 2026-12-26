// P10.1.36 — contagem de "mensagens aguardando resposta" por projeto, para as pendências do Início.
// Uma leitura por Brain ao entrar no Início (ou voltar à janela/reconectar); a tela de Mensagens também a atualiza ao carregar. Sem polling.
import { useSyncExternalStore } from 'react'
import { oGet } from './obrainApi'

let counts = {}               // project -> n
let loaded = {}
let snap = { counts }
const subs = new Set()
const inflight = {}
const emit = () => { snap = { counts }; subs.forEach(f => f()) }

export function setMsgWaiting(project, n) {
  if (!project || !Number.isFinite(n) || counts[project] === n) { loaded[project] = true; return }
  counts = { ...counts, [project]: n }; loaded[project] = true; emit()
}
export function loadMsgWaiting(project, { force = false } = {}) {
  if (!project || project === 'global') return Promise.resolve()
  if (inflight[project]) return inflight[project]
  if (!force && loaded[project]) return Promise.resolve()
  inflight[project] = oGet('mensagens', { project }).then(r => { if (r && r.ok) setMsgWaiting(project, Number(r.waiting) || 0) })
    .catch(() => {}).finally(() => { delete inflight[project] })
  return inflight[project]
}
export const reloadMsgWaiting = () => Object.keys(loaded).forEach(p => loadMsgWaiting(p, { force: true }))
export const useMsgWaiting = () => useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, () => snap).counts
export function _resetMsgWaitForTests() { counts = {}; loaded = {}; emit() }
