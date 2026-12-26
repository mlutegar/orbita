// Harness P10.1.35: componentes REAIS (resposta do Claude com o botão de envio, faixa da aba, janela de envio, chip de seleção,
// cartão "Resultado recebido", ajuda de "Recuperar relatório") com a API mockada pelo Playwright.
import React, { useEffect } from 'react'
import { createRoot } from 'react-dom/client'
import '../../src/index.css'
import '../../src/components/obrain/obrain.css'
import { AppProvider, useApp } from '../../src/context/AppContext'
import { UiActionsProvider } from '../../src/context/UiActionsContext'
import Message from '../../src/components/chat/Message'
import ExecTabBanner from '../../src/components/obrain/ExecTabBanner'
import ExecRunPanel from '../../src/components/obrain/ExecRunPanel'
import ReceivedResults from '../../src/components/obrain/ReceivedResults'
import { BrainSendHost, BrainSendButton, BrainSendSelection } from '../../src/components/obrain/BrainSend'
import { putRun } from '../../src/components/obrain/execStore'

const P = 'c:\\proj\\alfa'
const TAB = 'k1'
const REAL = (state, label, extra = {}) => ({ state, label, reason: '', reason_code: '', variant: '', can_resume: false, can_recover: false, recovered: false, tab: 'open', last_activity: 200, ...extra })
const RUN = { id: 'run_1', project_key: P, cwd: P, code: 'P1', kind: 'exec', attempt: 1, state: 'sent', outcome: null, tab_key: TAB, claude_session_id: 's1', has_report: false,
  report_complete: false, report_state: 'none', created_at: 100, updated_at: 200, model: 'claude-sonnet-5-5', real: REAL('stopped', 'Parado') }
const ANSWER = 'Concluí a tarefa: **12 testes** passaram, commit `abc1234` e push feitos.\n\nArquivos: `src/app.js`, `src/util.js`.'

function Scene() {
  const { dispatch } = useApp()
  const q = new URLSearchParams(location.search)
  const scene = q.get('scene') || 'linked'
  useEffect(() => {
    document.body.classList.toggle('light', q.get('theme') === 'light')
    dispatch({ type: 'SET_TABS', tabs: { [TAB]: { key: TAB, name: 'Aba P1', path: P, items: [], busy: false, backend: 'claude' } } })
    if (scene === 'linked' || scene === 'recovery') putRun(P, scene === 'recovery'
      ? { ...RUN, outcome: 'unknown', real: REAL('interrupted', 'Interrompido · recuperável', { reason: 'O Órbita foi encerrado durante a execução.', can_resume: true, can_recover: true, tab: 'closed' }) } : RUN)
  }, [])   // eslint-disable-line react-hooks/exhaustive-deps
  const item = { type: 'assistant', id: 'm1', text: ANSWER, ts: 1 }
  return (
    <div style={{ maxWidth: 760, margin: '0 auto', padding: 8 }}>
      <BrainSendHost />
      <BrainSendSelection tabKey={TAB} />
      {scene === 'linked' && <ExecTabBanner tabKey={TAB} />}
      {scene !== 'received' && scene !== 'recovery' && <div data-testid="hdr-like" style={{ display: 'flex', gap: 8, padding: '6px 0' }}>
        <BrainSendButton tabKey={TAB} testid="hdr-brainsend" label="Enviar ao Brain" /></div>}
      {scene !== 'received' && scene !== 'recovery' && <Message item={item} tabKey={TAB} isGrouped={false} isStreaming={false} />}
      {scene === 'received' && <ReceivedResults project={P} />}
      {scene === 'recovery' && <ExecRunPanel run={{ ...RUN, outcome: 'unknown', real: REAL('interrupted', 'Interrompido · recuperável', { reason: 'O Órbita foi encerrado durante a execução.', can_resume: true, can_recover: true, tab: 'closed' }) }} project={P} />}
    </div>
  )
}
createRoot(document.getElementById('r')).render(<AppProvider><UiActionsProvider><Scene /></UiActionsProvider></AppProvider>)
