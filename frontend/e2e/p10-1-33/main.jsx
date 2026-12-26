// Harness P10.1.33: componentes REAIS (painel de execução com estado real, recuperação/retomada, exclusão de prompt) com API mockada pelo Playwright.
import React, { useEffect } from 'react'
import { createRoot } from 'react-dom/client'
import '../../src/index.css'
import '../../src/components/obrain/obrain.css'
import { AppProvider, useApp } from '../../src/context/AppContext'
import ExecRunPanel from '../../src/components/obrain/ExecRunPanel'
import PromptCard from '../../src/components/obrain/PromptCard'
import { putRun } from '../../src/components/obrain/execStore'

const P = 'c:\\proj\\alfa'
const R = (state, label, extra = {}) => ({ state, label, reason: '', reason_code: '', variant: '', can_resume: false, can_recover: false, recovered: false, tab: 'missing', last_activity: 200, ...extra })
const run = (id, code, real, extra = {}) => ({ id, project_key: P, code, kind: 'exec', attempt: 1, state: 'sent', outcome: null, tab_key: 'k_' + id, claude_session_id: 's-' + id,
  has_report: false, report_complete: false, report_state: 'none', created_at: 100, updated_at: 200, model: 'claude-sonnet-5-5', real, ...extra })

export const SCENES = {
  interrupted: [run('run_1', 'P1', R('interrupted', 'Interrompido · recuperável', { reason: 'O Órbita foi encerrado (ou o computador desligou) durante a execução.', can_resume: true, can_recover: true }), { outcome: 'unknown' })],
  states: [
    run('run_a', 'P1', R('running', 'Executando', { tab: 'open' })),
    run('run_b', 'P2', R('stopped', 'Parado', { reason: 'A aba está aberta, sem processo ativo (ex.: suspensa por ociosidade) e sem conclusão registrada.', can_resume: true })),
    run('run_c', 'P3', R('unknown', 'Desconhecido', { reason: 'A execução não tem sessão do Claude vinculada e nenhuma transcrição correspondente foi encontrada.' }), { outcome: 'unknown', claude_session_id: null }),
    run('run_d', 'P4', R('completed', 'Concluído com relatório', { tab: 'open' }), { state: 'completed', outcome: 'done', has_report: true, report_complete: true, report_state: 'available' }),
    run('run_e', 'P5', R('completed', 'Concluído com relatório · recuperado (pode estar incompleto)', { variant: 'recovered', recovered: true }), { state: 'completed', outcome: 'done', has_report: true, report_state: 'available' }),
    run('run_f', 'P6', R('deleted', 'Excluído', { reason: 'O prompt ou a sessão foram removidos pelo usuário (a transcrição do Claude Code é preservada).' }), { outcome: 'unknown' }),
  ],
}

function Scene() {
  const { dispatch } = useApp()
  const q = new URLSearchParams(location.search)
  const scene = q.get('scene') || 'states'
  useEffect(() => {
    document.body.classList.toggle('light', q.get('theme') === 'light')
    dispatch({ type: 'SET_TABS', tabs: {} })
    ;(SCENES[scene] || []).forEach(r => putRun(P, r))
  }, [])   // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div style={{ maxWidth: 760, margin: '0 auto', padding: 8 }}>
      {(SCENES[scene] || []).map(r => <ExecRunPanel key={r.id} run={r} project={P} />)}
      {scene === 'delete' && <PromptCard project={P} code="P1" title="Tarefa" text="corpo do prompt" status="sent" canExecute={false} runs={[]} onChanged={() => { window.__changed = (window.__changed || 0) + 1 }} />}
    </div>
  )
}
createRoot(document.getElementById('r')).render(<AppProvider><Scene /></AppProvider>)
