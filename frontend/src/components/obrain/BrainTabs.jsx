// P10.1.40 — "Abas abertas (N)" dentro do modo Brain: ver estado, abrir e fechar (uma ou as concluídas) sem sair do Brain.
// Fechar usa o mecanismo existente (só o processo daquela aba; reabrível com resume). Atualiza por eventos; sem polling.
import React, { useEffect, useMemo, useRef, useState } from 'react'
import Icon from '../Icon'
import { useApp } from '../../context/AppContext'
import useTabActions from '../../hooks/useTabActions'
import { timeAgoShort } from '../../hooks/useClosedTabs'
import { api, apiFetch } from '../../api'
import { useExecRuns } from './execStore'
import { deriveExecState } from './execState'
import { closeWrap, refreshWrap } from './wrapStore'
import { useAllWrapSuggested } from '../SidebarHome'
import { TAB_STATE_TEXT, tabStateOf, latestRunForTab, lastActivityTs, closeReasons, groupTabs, sameProject, inProject, projectPaths } from '../../utils/brainTabs'

const OPEN_KEY = 'orbita.brainTabsOpen'
const SCOPE_KEY = 'orbita.brainTabsScope'
const UNDO_MS = 8000
const read = (k, d) => { try { return localStorage.getItem(k) || d } catch { return d } }
const save = (k, v) => { try { localStorage.setItem(k, v) } catch { /* sem storage */ } }

async function closeCheck(key) {
  try {
    const r = await apiFetch('/api/close/check?key=' + encodeURIComponent(key), { timeout: 10000 })
    const d = await r.json()
    return r.ok && d.ok ? d : null
  } catch { return null }
}

/** `project`: caminho do Brain selecionado (null no Brain global: mostra todas). `projects`: Brains cadastrados. */
export default function BrainTabs({ project, paths, projects, onNavigate }) {
  const { state, dispatch } = useApp()
  const { closeTab } = useTabActions()
  const runs = useExecRuns()
  const [open, setOpen] = useState(() => read(OPEN_KEY, '1') !== '0')
  const [scopePref, setScope] = useState(() => (read(SCOPE_KEY, 'project') === 'all' ? 'all' : 'project'))
  const scope = project ? scopePref : 'all'
  const [confirm, setConfirm] = useState(null)      // { key, reasons }
  const [closed, setClosed] = useState(null)        // { key, name } — "Fechada · Reabrir"
  const [batch, setBatch] = useState(false)
  const [busy, setBusy] = useState(false)
  const inflight = useRef(new Set())                // duplo toque
  const live = useRef(state.tabs)
  live.current = state.tabs

  const groups = useMemo(() => groupTabs(state.tabs, state.tabOrder, scope, paths), [state.tabs, state.tabOrder, scope, paths])
  const total = groups.reduce((n, g) => n + g.keys.length, 0)

  const scoped = useMemo(() => (projects || []).filter(p => p.path && (scope === 'all' || sameProject(p.path, project))), [projects, scope, project])
  const suggestedAll = useAllWrapSuggested(scoped, state.tabs)
  const done = suggestedAll.filter(i => state.tabs[i.tab_key])
  const sig = (state.tabOrder || []).join('|')
  const scopedSig = scoped.map(p => p.path).join('|')
  useEffect(() => {          // ao abrir a lista e quando abas abrem/fecham: uma releitura das sugestões de cada Brain com aba
    for (const p of scoped) if (Object.values(live.current).some(t => inProject(t.path, projectPaths(p)))) refreshWrap(p.path)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sig, scopedSig])

  useEffect(() => {
    if (!closed) return
    const h = setTimeout(() => setClosed(null), UNDO_MS)
    return () => clearTimeout(h)
  }, [closed])
  useEffect(() => { setConfirm(null); setBatch(false) }, [project, scope])

  const flash = (text, kind = 'info') => dispatch({ type: 'SET_FLASH', flash: { text, kind, duration: 5000 } })
  const openTab = (key) => { dispatch({ type: 'SWITCH_TAB', key }); dispatch({ type: 'SET_SCREEN', screen: 'chat' }); onNavigate?.() }

  const doClose = async (key, force = false) => {
    const name = live.current[key]?.name || 'aba'
    const ok = await closeTab(key, { skipConfirm: true, silent: true, keep: true, force })
    if (ok) setClosed({ key, name })
    else if (ok === false) flash('Não foi possível fechar a aba. Tente novamente.', 'err')
  }
  const askClose = async (key, confirmed = false) => {
    if (inflight.current.has(key)) return
    inflight.current.add(key)
    try {
      if (!confirmed) {
        const check = await closeCheck(key)
        const tab = live.current[key]
        if (!tab || check?.open === false) return          // outra janela já fechou
        const reasons = closeReasons(tab, check)
        if (reasons.length) { setConfirm({ key, reasons }); return }
      }
      setConfirm(null)
      await doClose(key)
    } finally { inflight.current.delete(key) }
  }

  const reopen = async () => {
    const c = closed
    if (!c || inflight.current.has(c.key)) return
    inflight.current.add(c.key)
    setClosed(null)
    dispatch({ type: 'HOLD_SCREEN', value: true })       // a aba volta sem tirar o usuário do Brain
    try {
      const r = await api('/api/closed/reopen', { key: c.key }, { timeout: 45000, noRetry: true })
      const d = await r.json().catch(() => ({}))
      if (!r.ok || d.error) flash(`Não foi possível reabrir: ${d.error || 'tente novamente'}`, 'err')
    } catch { flash('Erro de conexão ao reabrir a aba', 'err') } finally {
      inflight.current.delete(c.key)
      setTimeout(() => dispatch({ type: 'HOLD_SCREEN', value: false }), 4000)
    }
  }

  const closeDone = async () => {
    if (busy || !done.length) return
    setBusy(true)
    try {
      const by = {}
      for (const i of done) (by[i.project] = by[i.project] || []).push(i.run_id)
      let n = 0, skipped = 0
      for (const [p, ids] of Object.entries(by)) {
        const r = await closeWrap(p, ids)
        n += r.closed ?? 0
        skipped += r.ok ? (r.results || []).filter(x => x.result === 'not_eligible').length : ids.length
      }
      flash(`${n} sessão(ões) encerrada(s)${skipped ? `; ${skipped} ficaram abertas` : ''}. Nada foi apagado; reabra pelas abas fechadas.`, skipped ? 'warn' : 'info')
      setBatch(false)
    } catch { flash('Erro de conexão ao fechar as concluídas. Confira a lista e tente de novo.', 'err') } finally { setBusy(false) }
  }

  const row = (key) => {
    const t = state.tabs[key]
    const run = latestRunForTab(runs.byProject, key)
    const st = tabStateOf(t, run ? deriveExecState(run, null, t) : null)
    const ts = lastActivityTs(t)
    const name = t.name || 'aba'
    return (
      <div key={key} role="listitem" data-testid="sb-tab" data-key={key} data-state={st}>
        <div className="sb-bt-row">
          <button type="button" className="sb-tab-open" onClick={() => openTab(key)} title={`Abrir ${name}`} data-testid="sb-tab-open">
            <span className="sb-tab-name">{name}</span>
            <span className="sb-tab-meta">
              <span className={'sb-tab-st ' + st}>{TAB_STATE_TEXT[st]}</span>
              {run?.code && <span data-testid="sb-tab-code">· {run.code}</span>}
              {ts > 0 && <span>· {timeAgoShort(ts)}</span>}
            </span>
          </button>
          <button type="button" className="sb-tab-x" onClick={() => askClose(key)} aria-label={`Fechar aba ${name}`} title="Fechar (continua reabrível)" data-testid="sb-tab-close"><Icon name="x" size="sm" /></button>
        </div>
        {confirm?.key === key && (
          <div className="sb-tab-confirm" role="alertdialog" aria-label={`Confirmar fechamento de ${name}`} data-testid="sb-tab-confirm">
            <span>Fechar mesmo assim? Motivo: {confirm.reasons.join('; ')}.</span>
            <span className="sb-tab-actions">
              <button type="button" className="ob-wrap-b primary" onClick={() => askClose(key, true)} data-testid="sb-tab-confirm-yes">Fechar</button>
              <button type="button" className="ob-wrap-b" onClick={() => setConfirm(null)} data-testid="sb-tab-confirm-no">Cancelar</button>
            </span>
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="sb-tabs" data-testid="sb-tabs">
      <button type="button" className="sb-tabs-head" aria-expanded={open} onClick={() => { save(OPEN_KEY, open ? '0' : '1'); setOpen(!open) }} data-testid="sb-tabs-toggle">
        <span className={'sb-brains-caret' + (open ? ' open' : '')} aria-hidden>›</span>
        <span>Abas abertas ({total})</span>
      </button>
      {closed && (
        <div className="sb-tabs-closed" role="status" data-testid="sb-tab-closed">
          <span className="sb-tab-name">Fechada: {closed.name}</span>
          <button type="button" className="ob-wrap-b" onClick={reopen} data-testid="sb-tab-reopen">Reabrir</button>
        </div>
      )}
      {open && (<>
        {project && (
          <div className="sb-tabs-scope" role="group" aria-label="Filtro de abas">
            {[['project', 'Deste projeto'], ['all', 'Todas']].map(([v, label]) => (
              <button key={v} type="button" className={scope === v ? 'on' : ''} aria-pressed={scope === v} onClick={() => { save(SCOPE_KEY, v); setScope(v) }} data-testid={'sb-tabs-scope-' + v}>{label}</button>
            ))}
          </div>
        )}
        {done.length > 0 && (
          <button type="button" className="sb-tabs-done" aria-expanded={batch} onClick={() => setBatch(!batch)} data-testid="sb-tabs-done">Fechar concluídas ({done.length})</button>
        )}
        {batch && done.length > 0 && (
          <div className="sb-tab-confirm" role="alertdialog" aria-label="Confirmar fechamento das concluídas" data-testid="sb-tabs-done-confirm">
            {done.map(i => <span key={i.run_id}><b>{i.code}</b> · {state.tabs[i.tab_key]?.name}{i.warn ? ` · ${i.warn}` : ''}</span>)}
            <span>Nada é apagado; cada sessão continua reabrível.</span>
            <span className="sb-tab-actions">
              <button type="button" className="ob-wrap-b primary" disabled={busy} onClick={closeDone} data-testid="sb-tabs-done-yes">Fechar {done.length}</button>
              <button type="button" className="ob-wrap-b" disabled={busy} onClick={() => setBatch(false)}>Cancelar</button>
            </span>
          </div>
        )}
        <div className="sb-tabs-list" role="list">
          {groups.map(g => (
            <React.Fragment key={g.id}>
              {scope === 'all' && <div className="sb-tabs-group" data-testid="sb-tabs-group">{g.name}</div>}
              {g.keys.map(row)}
            </React.Fragment>
          ))}
          {total === 0 && <div className="sb-brains-empty">Nenhuma aba aberta{scope === 'project' ? ' neste projeto' : ''}.</div>}
        </div>
      </>)}
    </div>
  )
}
