// Utilitários puros da barra "Em segundo plano" (testáveis em Node, sem React).

export const BG_STATUS = { running: 'Rodando', completed: 'Concluída', failed: 'Falhou', stopped: 'Parada' }

export function formatElapsed(sec) {
  sec = Math.max(0, Math.floor(sec))
  if (sec < 60) return `${sec}s`
  const m = Math.floor(sec / 60)
  if (m < 60) return `${m}min ${sec % 60}s`
  return `${Math.floor(m / 60)}h ${m % 60}min`
}

/** Aplica um evento `bg_task` (start/update/end) na lista da aba. */
export function mergeBgTask(list, task) {
  const cur = list || []
  return cur.some(t => t.id === task.id) ? cur.map(t => (t.id === task.id ? task : t)) : [...cur, task]
}

/** Tarefas que passaram de "running" para outro estado entre dois snapshots. */
export function finishedSince(prevStatuses, tasks) {
  return tasks.filter(t => prevStatuses[t.id] === 'running' && t.status !== 'running')
}
