// P10.1 — Órbita Brain: Brain global + um Brain permanente por projeto (conversa, conhecimento, prompts, decisões, pendências, memória).
import React, { useCallback, useEffect, useState } from 'react'
import { useApp } from '../../context/AppContext'
import Icon from '../Icon'
import ObrainChat from '../obrain/ObrainChat'
import ObrainKnowledge from '../obrain/ObrainKnowledge'
import ObrainPrompts from '../obrain/ObrainPrompts'
import ObrainMemory from '../obrain/ObrainMemory'
import ObrainSession from '../obrain/ObrainSession'
import { GitBadge } from '../obrain/GitPanel'
import { oGet, GLOBAL } from '../obrain/obrainApi'
import { obrainSet, useObrain } from '../obrain/obrainStore'
import '../obrain/obrain.css'

const TABS = [
  ['chat', 'Conversa'], ['kb', 'Conhecimento'], ['prompts', 'Prompts'], ['decisions', 'Decisões'], ['pending', 'Pendências'], ['memory', 'Memória'], ['session', 'Sessão'],
]
const DEC = ['decision'], PEN = ['pending'], MEM = ['fact', 'hypothesis', 'plan', 'result']

export default function ObrainScreen({ active }) {
  const { dispatch } = useApp()
  const ui = useObrain()
  const [cfg, setCfg] = useState(null)
  const [denied, setDenied] = useState('')
  const [tick, setTick] = useState(0)
  const [flash, setFlash] = useState('')

  const load = useCallback(async () => {
    const r = await oGet('config')
    if (r.status === 403) { setDenied(r.error || 'Apenas o administrador usa o Órbita Brain.'); return }
    if (r.ok !== false) { setDenied(''); setCfg(r) }
  }, [])
  useEffect(() => { if (active) load() }, [active, load])
  // P10.1.4: base associada/removida/padrão alterada (nesta ou em outra janela) → recarrega já; sem reiniciar o Órbita
  useEffect(() => {
    const f = (e) => { if ((e.detail || {}).event === 'config' || (e.detail || {}).event === 'reconnected') load() }
    window.addEventListener('orbita-obrain', f)
    return () => window.removeEventListener('orbita-obrain', f)
  }, [load])

  const close = () => dispatch({ type: 'SET_SCREEN', screen: 'chat' })
  const openSettings = () => { dispatch({ type: 'SET_SCREEN', screen: 'settings' }); setTimeout(() => window.dispatchEvent(new CustomEvent('orbita-settings-section', { detail: 'obrain' })), 0) }

  const isGlobal = ui.project === GLOBAL
  const proj = cfg?.projects?.find(p => p.path === ui.project)
  const assoc = isGlobal ? (cfg?.global_base_id ? { base_id: cfg.global_base_id, project_id: '' } : null) : proj?.association
  const name = isGlobal ? 'Órbita Brain (global)' : `${proj?.name || 'Projeto'} Brain`
  const tab = TABS.some(t => t[0] === ui.tab) ? ui.tab : 'chat'

  return (
    <div className={'scr' + (active ? ' on' : '')} id="obrain" data-testid="obrain-screen">
      <div className="top">
        <button onClick={close} style={{ background: 'var(--gray)', color: 'var(--fg)' }}>‹ Voltar</button>
        <div className="title">Órbita Brain</div>
        <button onClick={openSettings} aria-label="Configurar bases" title="Configurar bases" style={{ background: 'var(--gray)', color: 'var(--fg)' }}><Icon name="settings" /></button>
      </div>
      {denied ? <div className="pad"><div className="st-msg err" role="status">{denied}</div></div> : !cfg ? <div className="pad st-row-desc">Carregando…</div> : (
        <div className="ob-wrap">
          <aside className="ob-side" aria-label="Brains">
            <select className="txt ob-side-select" value={ui.project} onChange={e => obrainSet({ project: e.target.value, tab: 'chat' })} aria-label="Brain" data-testid="ob-select">
              <option value={GLOBAL}>Órbita Brain (global)</option>
              {cfg.projects.map(p => <option key={p.key} value={p.path}>{p.name} Brain{p.association ? '' : ' (sem base)'}</option>)}
            </select>
            <button className={'ob-brain' + (isGlobal ? ' on' : '')} onClick={() => obrainSet({ project: GLOBAL })} data-testid="ob-brain-global">
              <Icon name="brain" /> <span className="ob-grow">Brain global</span></button>
            <div className="ob-side-sep">Projetos</div>
            {cfg.projects.length === 0 && <div className="st-row-desc" style={{ padding: 8 }}>Nenhum projeto aberto.</div>}
            {cfg.projects.map(p => (
              <button key={p.key} className={'ob-brain ob-brain-proj' + (ui.project === p.path ? ' on' : '')} onClick={() => obrainSet({ project: p.path })} data-testid="ob-brain-proj" title={p.path}>
                <Icon name="brain" /> <span className="ob-grow">{p.name} Brain</span>
                <span className={'ob-dot ' + (p.association ? 'ob-ok' : 'ob-muted')} title={p.association ? 'base associada' : 'sem base'} />
              </button>))}
          </aside>
          <main className="ob-main">
            <header className="ob-head">
              <div className="ob-title"><Icon name="brain" /> <b data-testid="ob-title">{name}</b>
                <span className="ob-badge ob-brain-tag">Brain · permanente</span></div>
              <div className="ob-head-r"><GitBadge baseId={assoc?.base_id} onClick={() => obrainSet({ tab: 'kb' })} />
                {!assoc && <button className="ob-link" onClick={openSettings}>configurar base</button>}</div>
            </header>
            <nav className="ob-tabs" role="tablist">
              {TABS.map(([id, label]) => <button key={id} role="tab" aria-selected={tab === id} className={tab === id ? 'on' : ''} onClick={() => obrainSet({ tab: id })} data-testid={`ob-tab-${id}`}>{label}</button>)}
            </nav>
            {flash && <div className="st-msg ok" role="status">{flash}</div>}
            <div className="ob-content" key={ui.project + tab + (tab === 'chat' ? '' : tick)}>
              {tab === 'chat' && <ObrainChat project={ui.project} projectName={name} engines={cfg.engines} defaultEngine={cfg.default_engine}
                onSaved={(m) => { setTick(t => t + 1); if (typeof m === 'string') { setFlash(m); setTimeout(() => setFlash(''), 3500) } }} />}
              {tab === 'kb' && <ObrainKnowledge project={ui.project} baseId={assoc?.base_id} projectId={assoc?.project_id} isGlobal={isGlobal} />}
              {tab === 'prompts' && <ObrainPrompts project={ui.project} />}
              {tab === 'decisions' && <ObrainMemory project={ui.project} kinds={DEC} title="Decisões registradas" />}
              {tab === 'pending' && <ObrainMemory project={ui.project} kinds={PEN} title="Pendências" />}
              {tab === 'session' && <ObrainSession project={ui.project} onSaved={() => setTick(t => t + 1)} />}
              {tab === 'memory' && <ObrainMemory project={ui.project} kinds={MEM} title="Memória estruturada" defaultKind="hypothesis" />}
            </div>
          </main>
        </div>)}
    </div>
  )
}
