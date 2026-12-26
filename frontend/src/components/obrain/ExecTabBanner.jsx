// P10.1.12 — faixa na aba técnica de uma execução do Brain: "Voltar ao Brain" + estado + retorno do relatório (também aqui, após conclusão/reconexão).
import React from 'react'
import { useApp } from '../../context/AppContext'
import { useExecRuns, runForTab } from './execStore'
import { deriveExecState, viewText, REPORT_TEXT } from './execState'
import { useMsgStates } from '../../utils/msgStates'
import { obrainSet } from './obrainStore'
import { WrapStrip } from './SessionWrap'
import { BrainSendButton } from './BrainSend'

export default function ExecTabBanner({ tabKey }) {
  const { state, dispatch } = useApp()
  const snap = useExecRuns()
  const ms = useMsgStates()
  const run = runForTab(snap, tabKey)
  if (!run) return null
  const view = deriveExecState(run, ms.items[run.id] || null, state.tabs?.[tabKey], { interrupting: !!state.tabs?.[tabKey]?.cancelRequested })
  const back = () => { obrainSet({ project: run.cwd || run.project_key, tab: 'chat' }); dispatch({ type: 'SET_SCREEN', screen: 'obrain' }) }
  const rs = run.report_state || 'none'
  const tabsSig = Object.keys(state.tabs || {}).length + ':' + (run.outcome || '') + ':' + (state.tabs?.[tabKey]?.busy ? 1 : 0)
  return (<>
    <div className="ob-xbanner" data-testid="ob-xbanner" role="status">
      <span className="ob-xb-t">Execução do Brain · <b>{run.code}</b>{run.attempt > 1 ? ` (tentativa ${run.attempt})` : ''} · {viewText(run, view)}{run.outcome && run.has_report ? ` · ${REPORT_TEXT[rs]}` : ''}</span>
      <BrainSendButton tabKey={tabKey} testid="ob-xsend" className="ob-xbtn" />
      <button className="confirm-btn ob-xbtn" onClick={back} data-testid="ob-xback">Voltar ao Brain</button>
    </div>
    <div className="ob-wrap-host"><WrapStrip project={run.project_key} tabKey={tabKey} tabs={state.tabs} trigger={tabsSig} /></div>
  </>)
}
