// P10.1.24 — encerrar / reabrir prompt (controla SÓ a aba técnica vinculada; sessão, histórico, relatórios e versões ficam preservados).
// Reabrir retoma a sessão existente da aba fechada (/api/closed/reopen) e NUNCA reexecuta nada.
import React, { useCallback, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'
import { oPost } from './obrainApi'
import { putRun } from './execStore'

export function usePromptLifecycle(project) {
  const { state, dispatch } = useApp()
  const [busy, setBusy] = useState(false)
  const flash = useCallback((text, kind = 'info') => dispatch({ type: 'SET_FLASH', flash: { text, kind, duration: 5000 } }), [dispatch])

  const close = useCallback(async (run) => {
    if (!run || busy) return false
    const tab = run.tab_key ? state.tabs?.[run.tab_key] : null
    const active = !run.outcome && ['opened', 'sent'].includes(run.state)
    const working = active || (tab?.bgTasks || []).some(t => t.status === 'running')
    const queued = (tab?.queue || []).length
    const warn = []
    if (working || tab?.busy) warn.push('há trabalho em andamento, que será interrompido')
    if (tab?.permId) warn.push('há uma autorização pendente, que será negada')
    if (queued) warn.push(`há ${queued} mensagem(ns) pendente(s) na fila da aba`)
    if (warn.length && !window.confirm(`Encerrar ${run.code}: ${warn.join('; ')}. Sessão, histórico e relatórios ficam preservados e o prompt pode ser reaberto. Continuar?`)) return false
    setBusy(true)
    try {
      const r = await oPost('prompts/runs/close', { run_id: run.id, force: active || !!tab?.busy })
      if (!r.ok) { flash(r.error || 'Não foi possível encerrar o prompt.', 'err'); return false }
      putRun(project, r.run)
      if (tab) await api('/api/close', { key: run.tab_key, ...(warn.length ? { force: true } : {}) }).catch(() => flash('Prompt encerrado, mas a aba técnica não fechou. Feche-a manualmente.', 'warn'))
      return true
    } finally { setBusy(false) }
  }, [busy, project, state.tabs, flash])

  const reopen = useCallback(async (run) => {
    if (!run || busy) return false
    setBusy(true)
    try {
      let tabNote = ''
      if (run.tab_key && !state.tabs?.[run.tab_key]) {
        const x = await api('/api/closed/reopen', { key: run.tab_key }, { timeout: 45000, noRetry: true }).then(async rr => ({ ok: rr.ok, ...(await rr.json().catch(() => ({}))) })).catch(() => ({ ok: false }))
        if (!x.ok || x.error) tabNote = ` A aba técnica não pôde ser retomada${x.error ? ` (${x.error})` : ''}; nada foi reexecutado.`
      }
      const r = await oPost('prompts/runs/reopen', { run_id: run.id })
      if (!r.ok) { flash(r.error || 'Não foi possível reabrir o prompt.', 'err'); return false }
      putRun(project, r.run)
      flash(`${run.code} reaberto.${tabNote || ' A sessão foi retomada; nada foi reexecutado.'}`, tabNote ? 'warn' : 'info')
      return true
    } finally { setBusy(false) }
  }, [busy, project, state.tabs, flash])

  return { close, reopen, busy }
}

/** Botão único: "Encerrar prompt" ou "Reabrir prompt", conforme a última execução. Sem execução não há o que encerrar. */
export function LifecycleButton({ project, run, compact = false }) {
  const lc = usePromptLifecycle(project)
  if (!run) return null
  const closed = !!run.closed_at
  const label = closed ? 'Reabrir prompt' : 'Encerrar prompt'
  return <button className={compact ? 'ob-ico' : 'confirm-btn'} disabled={lc.busy} onClick={() => (closed ? lc.reopen(run) : lc.close(run))}
    title={closed ? 'Reabre o prompt e retoma a sessão existente (sem reexecutar)' : 'Fecha só a aba técnica; sessão, histórico e relatórios ficam preservados'}
    data-testid={closed ? 'ob-prompt-reopen' : 'ob-prompt-close'}>{compact ? <span className="ob-ico-t" style={{ display: 'inline' }}>{label}</span> : label}</button>
}
