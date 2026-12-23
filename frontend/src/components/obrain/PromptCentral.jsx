// P10.1.24 — central de prompts: contadores/filtros por estado real + linha de cada prompt com ações diretas.
// Tudo é DERIVADO de dados persistidos (prompt + execuções + relatório) e dos eventos já existentes (exec_update); nada é inventado.
import React, { useEffect, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { useMsgStates } from '../../utils/msgStates'
import { fmtDate, PROMPT_STATUS_LABEL } from './obrainApi'
import { obrainSet } from './obrainStore'
import { LifecycleButton } from './PromptLifecycle'
import { LIFE_TEXT, LIFE_ORDER, LIFE_ATTENTION, lifecycleOf, pendenciesOf, lastRunOf, fmtElapsed, elapsedOf } from './execState'

/** Ciclo de vida de cada prompt carregado: { [code]: { lf, runs, last, pend } } */
export function useLifecycles(items, runs) {
  const { state } = useApp()
  const ms = useMsgStates()
  const by = {}
  for (const r of runs) (by[r.code] = by[r.code] || []).push(r)
  const out = {}
  for (const p of items) {
    const rs = by[p.code] || []
    const lf = lifecycleOf(p, rs, (r) => ms.items[r.id] || null, (r) => (r.tab_key ? state.tabs?.[r.tab_key] : null))
    out[p.code] = { lf, runs: rs, last: lastRunOf(rs), pend: pendenciesOf(p, rs, lf) }
  }
  return out
}

export const attentionRank = (lf) => LIFE_ORDER.indexOf(lf.key)

export function CentralFilters({ counts, value, onChange }) {
  const attention = LIFE_ATTENTION.reduce((n, k) => n + (counts[k] || 0), 0)
  const chip = (k, label, n) => <button key={k} type="button" className={'ob-chip' + (value === k ? ' on' : '')} aria-pressed={value === k} onClick={() => onChange(value === k ? '' : k)} data-testid={`ob-life-${k || 'all'}`}>{label} <b>{n}</b></button>
  return (
    <div className="ob-chips" role="group" aria-label="Filtrar por estado" data-testid="ob-life-filters">
      {chip('attention', 'Precisam de atenção', attention)}
      {LIFE_ORDER.filter(k => counts[k]).map(k => chip(k, LIFE_TEXT[k], counts[k]))}
    </div>
  )
}

function useTick(active) {
  const [now, setNow] = useState(Date.now())
  useEffect(() => {
    if (!active) return undefined
    const t = setInterval(() => { if (document.visibilityState === 'visible') setNow(Date.now()) }, 1000)
    return () => clearInterval(t)
  }, [active])
  return now
}

export function PromptRow({ project, p, info, selected, onSelect }) {
  const { state, dispatch } = useApp()
  const { lf, last, pend } = info
  const live = !!last && !last.outcome && !last.closed_at
  const now = useTick(live)
  const tabOpen = !!(last?.tab_key && state.tabs?.[last.tab_key])
  const openTab = () => { dispatch({ type: 'SWITCH_TAB', key: last.tab_key }); dispatch({ type: 'SET_SCREEN', screen: 'chat' }) }
  const model = last?.model || (tabOpen ? (state.tabs[last.tab_key].actualModel || state.tabs[last.tab_key].model) : '')
  const upd = Math.max(p.updated_at || 0, last?.updated_at || 0)
  const tone = lf.key === 'failed' ? 'ob-err' : LIFE_ATTENTION.includes(lf.key) ? 'ob-warn' : lf.key === 'analyzed' ? 'ob-ok' : 'ob-muted'
  return (
    <div role="listitem" className={'ob-item ob-citem' + (selected ? ' on' : '')} data-testid="ob-prompt-item" data-code={p.code} data-life={lf.key}>
      <button type="button" className="ob-citem-main" onClick={onSelect} data-testid="ob-prompt-open">
        <b>{p.code}</b> <span className="ob-grow">{p.objective}</span>
        <span className={'ob-badge ' + tone} data-testid="ob-life-badge">{lf.label}</span>
      </button>
      <div className="st-row-desc ob-cmeta" data-testid="ob-cmeta">
        {last ? <>
          {last.attempt > 1 ? `tentativa ${last.attempt} · ` : ''}duração {fmtElapsed(elapsedOf(last, now))}
          {model ? ` · ${model}` : ''}
        </> : <>{PROMPT_STATUS_LABEL[p.status] || p.status}</>}
        {upd ? ` · atualizado ${fmtDate(upd)}` : ''}
        {last?.closed_at ? ` · encerrado ${fmtDate(last.closed_at)}` : ''}
      </div>
      {pend.length > 0 && <ul className="ob-cpend" data-testid="ob-cpend" aria-label="Pendências">{pend.map(x => <li key={x}>{x}</li>)}</ul>}
      <div className="ob-actions ob-cactions">
        <button className="confirm-btn ob-xbtn" onClick={() => obrainSet({ project, tab: 'chat' })} data-testid="ob-crow-chat">Abrir conversa</button>
        {tabOpen && <button className="confirm-btn ob-xbtn" onClick={openTab} data-testid="ob-crow-tab">{lf.view === 'waiting_auth' ? 'Responder (autorizar na aba)' : 'Abrir aba técnica'}</button>}
        {last && (last.has_report || last.report_state !== 'none') && <button className="confirm-btn ob-xbtn" onClick={onSelect} data-testid="ob-crow-report">{last.report_state === 'pending_review' ? 'Responder (revisar relatório)' : 'Ver relatório'}</button>}
        <LifecycleButton project={project} run={last} />
      </div>
    </div>
  )
}
