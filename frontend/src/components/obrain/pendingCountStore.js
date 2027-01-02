// P10.1.53 — "prompts não executados" por Brain, para o cabeçalho e a lista lateral. Sem requisição própria: a faixa "Pendentes"
// publica o que já carregou; Brain cuja conversa ainda não foi aberta nesta tela não tem contagem.
import { useSyncExternalStore } from 'react'
import { splitPending } from './pendingState'
import { runsFor } from './execStore'

let snapshot = { byProject: {}, focus: '' }
const subs = new Set()
const emit = (patch) => { snapshot = { ...snapshot, ...patch }; subs.forEach(f => f()) }
const merge = (project, patch) => emit({ byProject: { ...snapshot.byProject, [project]: { ...snapshot.byProject[project], ...patch } } })

export const publishPrompts = (project, prompts) => merge(project, { prompts })
export function publishFuCount(project, fu) { if (snapshot.byProject[project]?.fu !== fu) merge(project, { fu }) }
/** Pede à faixa do Brain `project` que se abra e apareça ('' = atendido). */
export const focusPending = (project) => emit({ focus: project })
export const usePendingCounts = () => useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, () => snapshot)

/** Mesma conta da faixa: prompts sem execução (recalculados com as execuções ao vivo) + continuações não enviadas. */
export function pendingCount(data, runs, project) {
  const d = data.byProject[project]
  if (!d?.prompts || !runs.byProject[runs.keyMap[project] || project]?.loaded) return 0
  return splitPending(d.prompts, runsFor(runs, project)).pending.length + (d.fu || 0)
}
