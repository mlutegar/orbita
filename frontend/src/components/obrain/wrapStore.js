// P10.1.32 — sugestão de encerramento de sessões concluídas. O servidor decide (critérios + bloqueios + git) e revalida ao fechar;
// aqui só se espelha. Atualização por EVENTO (exec_update, reconexão, aba aberta/fechada, janela visível) — sem polling.
// O Órbita nunca fecha sozinho: fechar só acontece num clique do usuário (Fechar / confirmação do lote).
import { useEffect, useSyncExternalStore } from 'react'
import { oGet, oPost } from './obrainApi'

let data = {}            // project -> { mode, items, loaded }
let snap = { data }
const subs = new Set()
const inflight = {}
const lastTrigger = {}
const emit = () => { snap = { data }; subs.forEach(f => f()) }

export function loadWrap(project, { force = false } = {}) {
  if (!project || project === 'global') return Promise.resolve()
  if (inflight[project]) return inflight[project]
  if (!force && data[project]?.loaded) return Promise.resolve()
  inflight[project] = oGet('session-wrap', { project }).then(r => {
    if (r.ok) { data = { ...data, [project]: { mode: r.mode, items: r.items || [], loaded: true } }; emit() }
  }).catch(() => {}).finally(() => { delete inflight[project] })
  return inflight[project]
}

const reloadAll = () => Object.keys(data).forEach(p => loadWrap(p, { force: true }))

if (typeof window !== 'undefined') {
  let t = null
  const soon = () => { clearTimeout(t); t = setTimeout(reloadAll, 400) }       // agrupa rajadas de eventos
  window.addEventListener('orbita-obrain', (e) => {
    const m = e.detail || {}
    if (m.event === 'exec_update' || m.event === 'reconnected') soon()
  })
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') soon() })
}

export const refreshWrap = (project) => loadWrap(project, { force: true })
export const dismissWrap = async (project, runId) => { const r = await oPost('session-wrap/dismiss', { project, run_id: runId }); await refreshWrap(project); return r }
export const recheckWrap = async (project, runId) => { const r = await oPost('session-wrap/recheck', { project, run_id: runId }, 30000); await refreshWrap(project); return r }
export const closeWrap = async (project, runIds) => { const r = await oPost('session-wrap/close', { project, run_ids: runIds }, 60000); await refreshWrap(project); return r }

/** Itens do projeto. `tabs` (state.tabs) retira na hora a sugestão de aba que voltou a trabalhar/pedir autorização, antes do servidor responder. */
export function useSessionWrap(project, tabs, trigger) {
  const s = useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, () => snap)
  const d = s.data[project]
  useEffect(() => { loadWrap(project) }, [project])
  // abrir/fechar abas ou terminar execuções muda o que é cabível: um refetch por mudança, nunca em laço
  useEffect(() => {
    if (!project || project === 'global' || trigger === undefined) return
    if (lastTrigger[project] !== undefined && lastTrigger[project] !== trigger) loadWrap(project, { force: true })
    lastTrigger[project] = trigger
  }, [project, trigger])
  const items = (d?.items || []).map(i => {
    const t = tabs?.[i.tab_key]
    return t && (t.busy || t.permId) ? { ...i, suggest: false, eligible: false } : i
  })
  return { mode: d?.mode || 'suggest', items, loaded: !!d?.loaded, suggested: items.filter(i => i.suggest) }
}

/** P10.1.36: lote de sessões concluídas de TODOS os projetos já carregados (Início). Carrega os que faltam; atualiza por evento, sem polling. */
export const useWrapData = () => useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, () => snap).data
