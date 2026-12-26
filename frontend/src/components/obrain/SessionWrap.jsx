// P10.1.32 — "Função concluída — fechar sessão?": faixa compacta (bloco do prompt e aba técnica), lote com confirmação e "Sessão encerrada · Reabrir".
// Fechar usa o mecanismo existente (só a aba daquele prompt; reabrível com resume). Nada é apagado e o estado do prompt não muda.
import React, { useState } from 'react'
import { useApp } from '../../context/AppContext'
import useClosedTabs from '../../hooks/useClosedTabs'
import { useSessionWrap, closeWrap, dismissWrap, recheckWrap } from './wrapStore'

function useFlash() {
  const { dispatch } = useApp()
  return (text, kind = 'info') => dispatch({ type: 'SET_FLASH', flash: { text, kind, duration: 5000 } })
}

const RESULT_TEXT = { not_eligible: 'não está mais elegível (houve atividade ou pendência)', not_found: 'execução não encontrada' }

/** Faixa de sugestão de UMA execução. Procura por runId (bloco do prompt) ou tabKey (aba técnica). */
export function WrapStrip({ project, runId, tabKey, tabs, trigger }) {
  const { items } = useSessionWrap(project, tabs, trigger)
  const flash = useFlash()
  const [busy, setBusy] = useState(false)
  const it = items.find(i => (runId ? i.run_id === runId : i.tab_key === tabKey))
  if (!it) return null
  const dirty = it.blockers?.find(b => b.code === 'uncommitted')
  if (!it.suggest && !dirty) return null
  if (dirty && (it.dismissed)) return null
  const close = async () => {
    if (busy) return
    setBusy(true)
    try {
      const r = await closeWrap(project, [it.run_id])
      const x = r.results?.[0]
      if (r.ok && (x?.result === 'closed' || x?.result === 'already_closed')) flash(`Sessão de ${it.code} encerrada. Conversa e relatório preservados; reabra quando quiser.`)
      else flash(`Não foi possível fechar ${it.code}: ${RESULT_TEXT[x?.result] || r.error || 'tente novamente'}.`, 'warn')
    } finally { setBusy(false) }
  }
  const keep = async () => { await dismissWrap(project, it.run_id) }
  if (!it.suggest) {         // bloqueado só por alterações não commitadas: motivo discreto + reverificar (ação explícita, não polling)
    return (
      <div className="ob-wrap blocked" data-testid="ob-wrap-blocked" role="status">
        <span className="ob-wrap-t">Sessão não sugerida para fechar: {dirty.text} ({it.git?.count || 0}).</span>
        <button className="ob-wrap-b" disabled={busy} onClick={async () => { setBusy(true); try { await recheckWrap(project, it.run_id) } finally { setBusy(false) } }} data-testid="ob-wrap-recheck">Verificar de novo</button>
      </div>
    )
  }
  return (
    <div className="ob-wrap" data-testid="ob-wrap-strip" data-run={it.run_id} role="status">
      <span className="ob-wrap-t">Função concluída — fechar sessão?{it.warn && <span className="ob-wrap-warn" data-testid="ob-wrap-warn"> · {it.warn}</span>}</span>
      <span className="ob-wrap-a">
        <button className="ob-wrap-b primary" disabled={busy} onClick={close} data-testid="ob-wrap-close">Fechar</button>
        <button className="ob-wrap-b" disabled={busy} onClick={keep} data-testid="ob-wrap-keep">Manter aberta</button>
      </span>
    </div>
  )
}

/** Ação em lote discreta: "N sessões concluídas podem ser fechadas" → lista + confirmação. */
export function WrapBatch({ project }) {
  const { state } = useApp()
  const { suggested } = useSessionWrap(project, state.tabs, Object.keys(state.tabs || {}).length)
  const flash = useFlash()
  const [open, setOpen] = useState(false)
  const [sel, setSel] = useState({})
  const [busy, setBusy] = useState(false)
  if (suggested.length < 2) return null
  const picked = suggested.filter(i => sel[i.run_id] !== false)
  const run = async () => {
    if (!picked.length || busy) return
    setBusy(true)
    try {
      const r = await closeWrap(project, picked.map(i => i.run_id))
      const n = r.closed ?? 0
      const skipped = (r.results || []).filter(x => x.result === 'not_eligible').length
      flash(`${n} sessão(ões) encerrada(s)${skipped ? `; ${skipped} não estavam mais elegíveis e ficaram abertas` : ''}. Nada foi apagado.`, skipped ? 'warn' : 'info')
      setOpen(false); setSel({})
    } finally { setBusy(false) }
  }
  return (
    <div className="ob-wrapbatch" data-testid="ob-wrap-batch">
      <button className="ob-wrap-link" onClick={() => setOpen(o => !o)} aria-expanded={open} data-testid="ob-wrap-batch-open">{suggested.length} sessões concluídas podem ser fechadas</button>
      {open && (
        <div className="ob-wrap-list" role="group" aria-label="Sessões concluídas" data-testid="ob-wrap-batch-list">
          {suggested.map(i => (
            <label key={i.run_id} className="ob-wrap-row">
              <input type="checkbox" checked={sel[i.run_id] !== false} onChange={e => setSel({ ...sel, [i.run_id]: e.target.checked })} />
              <span><b>{i.code}</b>{i.attempt > 1 ? ` · tentativa ${i.attempt}` : ''}{i.warn ? ` · ${i.warn}` : ''}</span>
            </label>))}
          <div className="st-row-desc">Cada sessão fecha só a aba do prompt, continua no histórico de abas fechadas e pode ser reaberta com a conversa. Nada é apagado.</div>
          <div className="ob-wrap-a">
            <button className="ob-wrap-b primary" disabled={busy || !picked.length} onClick={run} data-testid="ob-wrap-batch-confirm">Fechar {picked.length} sessão(ões)</button>
            <button className="ob-wrap-b" disabled={busy} onClick={() => setOpen(false)}>Cancelar</button>
          </div>
        </div>)}
    </div>
  )
}

/** "Sessão encerrada · Reabrir" (substitui o antigo "aba missing"). Reabre a MESMA conversa; não reenvia o prompt nem cria execução. */
export function ClosedSessionNote({ tabKey, compact = false }) {
  const { state } = useApp()
  const { reopen } = useClosedTabs()
  const [busy, setBusy] = useState(false)
  if (!tabKey || state.tabs?.[tabKey] || !(state.closedTabs || []).some(c => c.key === tabKey)) return null
  return (
    <span className={'ob-closedsess' + (compact ? ' compact' : '')} data-testid="ob-closed-session">
      <span>Sessão encerrada</span> · <button className="ob-wrap-link" disabled={busy} onClick={async () => { setBusy(true); try { await reopen(tabKey) } finally { setBusy(false) } }} data-testid="ob-closed-reopen">Reabrir</button>
    </span>
  )
}

/** Estado da aba no inventário (servidor): aberta · Sessão encerrada · Reabrir · sem registro. */
export function TabStateLabel({ tab, tabKey }) {
  if (!tab) return null
  if (tab.state === 'closed') return <span className="st-row-desc" data-testid="ob-tab-closed"> · <ClosedLabel tabKey={tabKey} /></span>
  if (tab.state === 'missing') return <span className="st-row-desc" data-testid="ob-tab-missing"> · aba sem registro para reabrir</span>
  return <span className="st-row-desc"> · aba aberta{tab.busy ? ' (ocupada)' : ''}</span>
}

function ClosedLabel({ tabKey }) {
  const { reopen } = useClosedTabs()
  const [busy, setBusy] = useState(false)
  return <><span>Sessão encerrada</span> · <button className="ob-wrap-link" disabled={busy || !tabKey} onClick={async () => { setBusy(true); try { await reopen(tabKey) } finally { setBusy(false) } }} data-testid="ob-closed-reopen">Reabrir</button></>
}
