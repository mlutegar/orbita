// P10.1.12 — armazenamento compartilhado das execuções de prompt (prompt_runs) no cliente.
// Uma requisição por projeto por vez; atualização por EVENTO (obrain/exec_update via SSE) e ao reconectar — sem polling por prompt.
// O servidor é a fonte da verdade: este store só espelha. Eventos duplicados/fora de ordem são resolvidos por `updated_at` e desfecho final.
import { useSyncExternalStore } from 'react'
import { oGet } from './obrainApi'

let byProject = {}            // project_key -> { runs: {id: run}, loaded: bool }
let pref = { mode: 'manual', auto_analyze: false }
let keyMap = {}               // parâmetro de projeto usado pela tela (caminho) -> project_key normalizado do servidor
let snapshot = { byProject, pref, keyMap }
const subs = new Set()
const inflight = {}
const emit = () => { snapshot = { byProject, pref, keyMap }; subs.forEach(f => f()) }

const TERMINAL = ['done', 'failed', 'cancelled']
// um desfecho concreto nunca volta atrás por evento atrasado; 'unknown' pode ser corrigido por um concreto
function newer(prev, next) {
  if (!prev) return true
  if (prev.outcome && prev.outcome !== 'unknown' && !next.outcome) return false
  if (prev.report_state === 'analyzed' && next.report_state !== 'analyzed') return false
  return (next.updated_at || 0) >= (prev.updated_at || 0)
}

export function putRun(projectParam, run) {
  if (!run || !run.id) return
  const projectKey = run.project_key || projectParam
  if (projectParam && run.project_key && keyMap[projectParam] !== run.project_key) keyMap = { ...keyMap, [projectParam]: run.project_key }
  const cur = byProject[projectKey] || { runs: {}, loaded: false }
  if (!newer(cur.runs[run.id], run)) return
  byProject = { ...byProject, [projectKey]: { ...cur, runs: { ...cur.runs, [run.id]: run } } }
  emit()
}

export function loadRuns(projectKey, { force = false } = {}) {
  if (!projectKey || projectKey === 'global') return Promise.resolve()
  if (inflight[projectKey]) return inflight[projectKey]
  if (!force && byProject[keyMap[projectKey] || projectKey]?.loaded) return Promise.resolve()
  inflight[projectKey] = oGet('prompts/runs', { project: projectKey }).then(r => {
    if (r.ok) {
      const runs = {}
      for (const x of r.runs || []) runs[x.id] = x
      const real = (r.runs || [])[0]?.project_key || keyMap[projectKey] || projectKey
      if (real !== projectKey) keyMap = { ...keyMap, [projectKey]: real }
      byProject = { ...byProject, [real]: { runs, loaded: true } }
      if (r.pref) pref = r.pref
      emit()
    }
  }).catch(() => {}).finally(() => { delete inflight[projectKey] })
  return inflight[projectKey]
}

function reloadAll() { new Set([...Object.keys(keyMap), ...Object.keys(byProject)]).forEach(k => { if (!Object.values(keyMap).includes(k) || keyMap[k]) loadRuns(k, { force: true }) }) }
export function setPref(p) { pref = p; emit() }

if (typeof window !== 'undefined') {
  window.addEventListener('orbita-obrain', (e) => {
    const m = e.detail || {}
    if (m.event === 'exec_update' && m.run) putRun(m.project || m.run.project_key, m.run)
    // reconexão (SSE caiu/voltou, app reaberto, celular desbloqueado): reconcilia com o servidor — nada é reenviado
    else if (m.event === 'reconnected') reloadAll()
  })
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') reloadAll()
  })
}

export const useExecRuns = () => useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, () => snapshot)
export const runsFor = (snap, projectParam, code) => Object.values(snap.byProject[snap.keyMap[projectParam] || projectParam]?.runs || {})
  .filter(r => !code || r.code === code).sort((a, b) => (a.attempt - b.attempt) || (a.created_at - b.created_at))
export const runForTab = (snap, tabKey) => {
  if (!tabKey) return null
  for (const p of Object.values(snap.byProject)) for (const r of Object.values(p.runs)) if (r.tab_key === tabKey) return r
  return null
}
export const isTerminal = (r) => !!r && (TERMINAL.includes(r.outcome) || r.outcome === 'unknown')
export function _resetExecStoreForTests() { byProject = {}; pref = { mode: 'manual', auto_analyze: false }; emit() }
