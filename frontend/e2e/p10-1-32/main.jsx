// Harness P10.1.32: monta os componentes REAIS (faixa na aba, bloco do prompt, lote, estado do inventário, configuração) com API mockada pelo Playwright.
import React, { useEffect } from 'react'
import { createRoot } from 'react-dom/client'
import '../../src/index.css'
import '../../src/components/obrain/obrain.css'
import { AppProvider, useApp } from '../../src/context/AppContext'
import ExecTabBanner from '../../src/components/obrain/ExecTabBanner'
import ExecRunPanel from '../../src/components/obrain/ExecRunPanel'
import { WrapBatch, TabStateLabel } from '../../src/components/obrain/SessionWrap'
import { putRun } from '../../src/components/obrain/execStore'
import { SessionWrapCard } from '../../src/components/obrain/ObrainSettings'

const P = 'c:\\proj\\alfa'
const run = (id, code, tab, extra = {}) => ({ id, project_key: P, code, kind: 'exec', attempt: 1, state: 'completed', outcome: 'done', tab_key: tab, claude_session_id: 's-' + id,
  has_report: true, report_complete: true, report_state: 'available', created_at: 100, updated_at: 200, finished_at: 200, model: 'claude-sonnet-5-5', ...extra })

function Scene() {
  const { state, dispatch } = useApp()
  const q = new URLSearchParams(location.search)
  const scene = q.get('scene') || 'tab'
  useEffect(() => {
    document.body.classList.toggle('light', q.get('theme') === 'light')
    const tab = (k, n) => ({ key: k, path: 'C:/proj/alfa', name: n, items: [], busy: false, ports: [], model: 'claude-sonnet-5-5', provider: 'claude', queue: [] })
    const tabs = { k1: tab('k1', 'P1'), k2: tab('k2', 'P2'), k3: tab('k3', 'P3') }
    if (scene === 'closed') delete tabs.k1
    dispatch({ type: 'SET_TABS', tabs })
    dispatch({ type: 'SET_CLOSED_TABS', items: scene === 'closed' ? [{ key: 'k1', name: 'P1', path: 'C:/proj/alfa' }] : [] })
    putRun(P, run('run_1', 'P1', 'k1')); putRun(P, run('run_2', 'P2', 'k2')); putRun(P, run('run_3', 'P3', 'k3'))
    window.__dispatch = dispatch
  }, [])   // eslint-disable-line react-hooks/exhaustive-deps
  if (scene === 'settings') return <SessionWrapCard />
  return (
    <div style={{ maxWidth: 760, margin: '0 auto', padding: 8 }}>
      {scene === 'tab' && <ExecTabBanner tabKey="k1" />}
      {scene === 'block' && <><ExecRunPanel run={run('run_1', 'P1', 'k1')} project={P} /><ExecRunPanel run={run('run_2', 'P2', 'k2')} project={P} compact /></>}
      {scene === 'closed' && <ExecRunPanel run={run('run_1', 'P1', 'k1')} project={P} />}
      {scene === 'batch' && <WrapBatch project={P} />}
      {scene === 'inventory' && <ul className="ob-orch-inv"><li><b>P1</b> objetivo <TabStateLabel tab={{ state: 'closed', busy: false }} tabKey="k1" /></li><li><b>P2</b> outro <TabStateLabel tab={{ state: 'missing' }} tabKey="kx" /></li><li><b>P3</b> aberto <TabStateLabel tab={{ state: 'open', busy: false }} tabKey="k3" /></li></ul>}
      <div id="tabs-json" style={{ display: 'none' }}>{Object.keys(state.tabs || {}).join(',')}</div>
    </div>
  )
}
createRoot(document.getElementById('r')).render(<AppProvider><Scene /></AppProvider>)
