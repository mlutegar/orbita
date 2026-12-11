import React, { useCallback, useEffect, useRef, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import { useUiActions } from '../../context/UiActionsContext'
import { copyToClipboard } from '../../utils/clipboard'
import { fmtDur, panelMode, headline, liveValues, cancelLabel, CANCEL_STEPS } from '../../utils/execHealth'
import RecoverSessionModal from './RecoverSessionModal'

/** Órbita P1.2 — monitor REAL da execução (nada simulado): tempo, última atividade, cancelamento e recuperação.
 *  Uma execução longa não é uma execução travada: só mostramos alerta quando o backend classifica assim. */
export default function ExecHealthPanel() {
  const { state, dispatch } = useApp()
  const key = state.activeKey
  const tab = key ? state.tabs[key] : null
  const busy = !!tab?.busy
  const [h, setH] = useState(null)
  const [at, setAt] = useState(0)
  const [now, setNow] = useState(Date.now())
  const [open, setOpen] = useState(false)
  const [msg, setMsg] = useState('')
  const [working, setWorking] = useState('')
  const { invoke } = useUiActions()
  const cancelling = !!(h?.cancel && !h.cancel.terminal)

  const load = useCallback(async () => {
    if (!key) return
    try {
      const r = await apiFetch('/api/exec/health?key=' + encodeURIComponent(key))
      if (r.ok) { setH(await r.json()); setAt(Date.now()) }
    } catch { /* sem rede: mantém o último estado conhecido */ }
  }, [key])

  // Consulta o backend: devagar enquanto só executa, depressa enquanto há cancelamento em curso.
  const loadRef = useRef(load)
  loadRef.current = load
  useEffect(() => { setH(null) }, [key])              // só ao trocar de aba (nunca no meio do polling)
  const polling = !!key && (busy || !!tab?.cancelRequested)
  const fast = cancelling || !!tab?.cancelRequested
  useEffect(() => {
    if (!polling) return undefined
    loadRef.current()
    const id = setInterval(() => loadRef.current(), fast ? 1500 : 5000)
    return () => clearInterval(id)
  }, [key, polling, fast])
  useEffect(() => { const id = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(id) }, [])

  useEffect(() => {
    if (tab?.cancelRequested && h && !h.busy && (!h.cancel || h.cancel.terminal)) {
      dispatch({ type: 'UPSERT_TAB', tab: { ...tab, cancelRequested: false } })
    }
  }, [h, tab, dispatch])

  const mode = panelMode(h)
  if (!key || !h || !mode) return null
  const v = liveValues(h, at, now)

  async function force() {
    const owned = (h.force?.owned || []).map(o => `${o.name || 'processo'} (PID ${o.pid})`).join(', ') || 'nenhum processo próprio encontrado'
    const kept = (h.force?.preserved || []).map(o => `${o.name || 'processo'} (PID ${o.pid})`).join(', ')
    const ok = await invoke('confirm', {
      title: 'Forçar encerramento desta execução?',
      message: `Serão encerrados SOMENTE os processos comprovadamente desta execução: ${owned}. `
        + (kept ? `Serão PRESERVADOS (serviços em escuta): ${kept}. ` : '')
        + 'Outras abas, projetos, servidores e bancos de dados não são tocados. '
        + 'Interromper uma execução NÃO desfaz alterações que ela já fez nos arquivos. O histórico e a fila são preservados.',
      confirmLabel: 'Forçar encerramento', danger: true,
    })
    if (!ok) return
    setWorking('force'); setMsg('')
    try {
      const r = await api('/api/exec/force', { key, confirm: true }, { noRetry: true, timeout: 30000 })
      const d = await r.json().catch(() => ({}))
      setMsg(r.ok && d.ok ? (d.noop ? (d.note || 'A execução já tinha terminado; nada foi encerrado.') : 'Execução encerrada. O histórico foi preservado.')
        : (d.error || 'Alguns processos não encerraram: ' + (d.survivors || []).join(', ')))
    } catch { setMsg('Sem resposta do Órbita.') }
    setWorking(''); load()
  }
  async function stopNow() {
    setWorking('cancel')
    try { await api('/api/exec/cancel', { key }, { noRetry: true, timeout: 15000 }) } catch { /* mostra pelo estado */ }
    setWorking(''); load()
  }
  async function copyDiag() {
    try {
      const d = await (await apiFetch('/api/session/diagnostic?key=' + encodeURIComponent(key))).json()
      setMsg((await copyToClipboard(d.text)) ? 'Diagnóstico copiado (sem conversas, tokens ou dados de clientes).' : 'Não foi possível copiar.')
    } catch { setMsg('Não foi possível montar o diagnóstico.') }
  }

  const warn = mode === 'attention' || h.cancel?.force_available
  const canForce = h.force?.supported && h.force?.allowed && (warn || cancelling)
  return (
    <div className={'exec-panel exec-panel--' + (warn ? 'warn' : mode === 'info' ? 'info' : 'live')} role="status"
      data-testid="exec-health" data-status={h.status} data-cancel={h.cancel?.state || ''}>
      <div className="exec-title">{headline(h) && h.status !== 'active' ? headline(h) : cancelling ? cancelLabel(h.cancel.state) : headline(h)}</div>
      {cancelling && (
        <ol className="exec-steps" data-testid="exec-steps">
          {CANCEL_STEPS.slice(0, 5).map(([s, label]) => {
            const idx = CANCEL_STEPS.findIndex(([x]) => x === h.cancel.state)
            const me = CANCEL_STEPS.findIndex(([x]) => x === s)
            return <li key={s} className={me < idx ? 'done' : me === idx ? 'now' : ''}>{label}</li>
          })}
        </ol>
      )}
      {h.reason && !cancelling && <div className="exec-reason">{h.reason}</div>}
      <ul className="exec-facts">
        <li>Em execução há: <b>{fmtDur(v.duration)}</b></li>
        <li>Última atividade: <b>há {fmtDur(v.idle)}</b>{h.last_event ? ` (${h.last_event})` : ''}</li>
        {h.cancel && <li>Cancelamento solicitado: <b>há {fmtDur(v.cancelSince)}</b>{h.cancel.attempts > 1 ? ` · ${h.cancel.attempts} cliques` : ''}</li>}
        <li>Ferramenta atual: <b>{h.current_tool || '—'}</b></li>
        <li>Tarefas em segundo plano: <b>{h.bg_running}</b>{h.bg_orphans ? ` · ${h.bg_orphans} órfã(s)` : ''}</li>
        <li>Processo: <b>{h.process.alive === true ? 'ativo' : h.process.alive === false ? 'encerrado' : 'desconhecido'}</b>
          {h.process.children_alive ? ` · ${h.process.children_alive} filho(s)` : ''}{h.process.orphans ? ` · ${h.process.orphans} órfão(s)` : ''}</li>
        <li>Conexão: <b>{state.sseDisconnected ? 'reconectando…' : 'ok'}</b>{h.reconnects ? ` · ${h.reconnects} reconexão(ões) do Claude` : ''}</li>
        {h.queue.pending > 0 && <li>Fila: <b>{h.queue.pending} pendente(s)</b>{h.queue.held ? ' · retida' : ''}</li>}
      </ul>
      {mode === 'info' && <div className="exec-reason">Isto não é um travamento: há processo(s) trabalhando. O Órbita não encerra nada sozinho.</div>}
      <div className="exec-actions">
        {h.cancel?.force_available || mode === 'attention' || !h.cancel_supported ? null
          : !cancelling && <button className="st-btn st-btn--sm" disabled={!!working} data-testid="exec-stop" onClick={stopNow}>Parar</button>}
        <button className="st-btn st-btn--sm" data-testid="exec-diag" onClick={copyDiag}>Ver diagnóstico</button>
        <button className="st-btn st-btn--sm" data-testid="exec-recover" onClick={() => setOpen(true)}>Recuperar sessão</button>
        {canForce && <button className="st-btn st-btn--sm st-btn--danger" disabled={!!working} data-testid="exec-force" onClick={force}>Forçar encerramento</button>}
      </div>
      {msg && <div className="exec-msg" data-testid="exec-msg">{msg}</div>}
      {open && <RecoverSessionModal sessionKey={key} onClose={() => { setOpen(false); load() }} />}
    </div>
  )
}
