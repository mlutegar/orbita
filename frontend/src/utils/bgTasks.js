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

// ── P39: indicador na sidebar / Visão Geral e notificação ao terminar ────────

export function runningTasks(tasks) {
  return (tasks || []).filter(t => t.status === 'running')
}

/** Tarefa terminou "bem"? (concluída com código 0 ou sem código). */
export function taskOk(t) {
  return t.status === 'completed' && (t.exit_code == null || t.exit_code === 0)
}

/** Ponto de aviso de uma tarefa que terminou: 'ok' (verde) ou 'fail' (vermelho). */
export function doneKind(t) {
  return taskOk(t) ? 'ok' : 'fail'
}

/** Combina o aviso anterior com um novo: falha vence sucesso (não esconde um erro). */
export function mergeDone(prev, next) {
  return prev === 'fail' || next === 'fail' ? 'fail' : next || prev || null
}

/** Texto curto "há quanto tempo roda" -> "pytest -q · 2min 5s". `nowMs` em milissegundos. */
export function taskLine(t, nowMs) {
  const label = t.command || t.description || t.id
  return `${label} · ${formatElapsed((nowMs - (t.started || 0) * 1000) / 1000)}`
}

/** Tooltip da aba: uma linha por tarefa rodando. */
export function bgTooltip(tasks, nowMs) {
  const run = runningTasks(tasks)
  if (!run.length) return ''
  const head = run.length === 1 ? '1 tarefa em segundo plano' : `${run.length} tarefas em segundo plano`
  return [head, ...run.map(t => '• ' + taskLine(t, nowMs))].join('\n')
}

/** Conteúdo da notificação de fim de tarefa (nome da aba, comando resumido, resultado). */
export function finishNotice(tabName, t) {
  const cmd = t.command || t.description || ''
  const short = cmd.length > 80 ? cmd.slice(0, 79) + '…' : cmd
  const code = t.exit_code != null ? ` (código ${t.exit_code})` : ''
  const result = taskOk(t) ? 'concluída' : (BG_STATUS[t.status] || t.status).toLowerCase()
  return {
    title: `${taskOk(t) ? '✅' : t.status === 'stopped' ? '⏹️' : '❌'} ${tabName || 'Aba'}`,
    body: `${short} — ${result}${code}`,
  }
}

/** Preferência "fechar a original ao duplicar": lê/grava 1 valor por aparelho (localStorage). */
export const CLOSE_ORIG_KEY = 'orbita:dup-close-orig'
export function loadCloseOrig(storage) {
  try { return storage.getItem(CLOSE_ORIG_KEY) === '1' } catch { return false }
}
export function saveCloseOrig(storage, on) {
  try { storage.setItem(CLOSE_ORIG_KEY, on ? '1' : '0') } catch { /* modo privado */ }
}

/** Motivos para confirmar antes de fechar a original (vazio = pode fechar direto). */
export function closeOrigWarnings(tab) {
  const out = []
  if (tab?.busy) out.push('o Claude está trabalhando nela')
  const n = runningTasks(tab?.bgTasks).length
  if (n) out.push(n === 1 ? 'há 1 tarefa em segundo plano rodando' : `há ${n} tarefas em segundo plano rodando`)
  return out
}
