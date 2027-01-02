// P10.1 — Órbita Brain: Brain global + um Brain permanente por projeto (conversa, conhecimento, prompts, decisões, pendências, memória).
// P10.1.7 — a navegação entre Brains vive na barra lateral ÚNICA (seção BRAINS); aqui só a área principal, em largura total.
import React, { useCallback, useEffect, useState } from 'react'
import { useApp } from '../../context/AppContext'
import useIsMobile from '../../hooks/useIsMobile'
import Icon from '../Icon'
import ObrainChat from '../obrain/ObrainChat'
import ObrainKnowledge from '../obrain/ObrainKnowledge'
import ObrainPrompts from '../obrain/ObrainPrompts'
import ObrainEvidencias from '../obrain/ObrainEvidencias'
import ObrainMemory from '../obrain/ObrainMemory'
import ObrainMensagens from '../obrain/ObrainMensagens'
import ObrainSession from '../obrain/ObrainSession'
import ObrainInstructions from '../obrain/ObrainInstructions'
import { GitBadge } from '../obrain/GitPanel'
import { oPost, GLOBAL } from '../obrain/obrainApi'
import { obrainSet, refreshBrainCfg, useBrainCfg, useObrain } from '../obrain/obrainStore'
import BrainBadges from '../obrain/BrainBadges'
import { usePendingCounts, pendingCount, focusPending } from '../obrain/pendingCountStore'
import { useExecRuns } from '../obrain/execStore'
import { brainTabCounts } from '../../utils/sidebarModes'
import '../obrain/obrain.css'

const TABS = [
  ['chat', 'Conversa'], ['kb', 'Conhecimento'], ['prompts', 'Prompts'], ['mensagens', 'Mensagens'], ['evidencias', 'Evidências'], ['decisions', 'Decisões'], ['pending', 'Pendências'], ['memory', 'Memória'], ['instr', 'Instruções'], ['session', 'Sessão'],
]
const DEC = ['decision'], PEN = ['pending'], MEM = ['fact', 'hypothesis', 'plan', 'result', 'context', 'preference', 'goal', 'activity']

function LocateBar({ project, onDone }) {
  const [path, setPath] = useState('')
  const [err, setErr] = useState('')
  const go = async () => {
    const r = await oPost('projects/locate', { project, path })
    if (r.ok) { setErr(''); onDone() } else setErr(r.error || 'Não foi possível usar esta pasta.')
  }
  return (
    <div className="ob-locate" data-testid="ob-locate">
      <span>A pasta deste projeto não está neste computador. Você pode consultar o Brain normalmente; para <b>executar prompts</b>, informe onde o repositório está:</span>
      <div className="ob-line"><input className="txt ob-grow" placeholder="Caminho do repositório neste computador" value={path} onChange={e => setPath(e.target.value)} data-testid="ob-locate-path" />
        <button className="confirm-btn" disabled={!path.trim()} onClick={go} data-testid="ob-locate-go">Usar esta pasta</button></div>
      {err && <div className="st-msg err" role="alert">{err}</div>}
    </div>
  )
}

// P10.1.11.1: sem Brain usado antes (ou o último não existe mais), o item "Brain" da barra mostra a seleção.
function BrainPicker({ cfg }) {
  const { dispatch } = useApp()
  const isMobile = useIsMobile()
  const items = [{ path: GLOBAL, name: 'Brain global' }, ...(cfg?.projects || []).map(p => ({ path: p.path, name: `${p.name} Brain`, off: !p.available }))]
  return (
    <div className="ob-picker pad" data-testid="ob-picker" role="region" aria-label="Escolher um Brain">
      <div className="ob-line"><button className="ob-iconbtn" data-testid="ob-sbtoggle" onClick={() => dispatch({ type: isMobile ? 'SIDEBAR_TOGGLE' : 'SET_SIDEBAR' })} aria-label={isMobile ? 'Abrir menu' : 'Recolher ou expandir a barra lateral'}>☰</button>
        <h2 className="ob-h">Escolha um Brain</h2></div>
      <p className="st-row-desc">Selecione o Brain para conversar. Da próxima vez o item <b>Brain</b> abre o último usado.</p>
      <div className="ob-picker-list" role="list">
        {items.map(it => (
          <button key={it.path} type="button" role="listitem" className="ob-picker-item" onClick={() => obrainSet({ project: it.path, tab: 'chat' })} data-testid="ob-picker-item">
            <Icon name="brain" /> <span>{it.name}</span>{it.off && <span className="st-row-desc"> · pasta indisponível aqui</span>}
          </button>
        ))}
      </div>
    </div>
  )
}

export default function ObrainScreen({ active }) {
  const { state, dispatch } = useApp()
  const ui = useObrain()
  const runs = useExecRuns()
  const pend = usePendingCounts()
  const isMobile = useIsMobile()
  const { cfg, denied } = useBrainCfg()
  const [tick, setTick] = useState(0)
  const [flash, setFlash] = useState('')

  const load = useCallback(() => refreshBrainCfg({ force: true }), [])
  useEffect(() => { if (active) refreshBrainCfg() }, [active])
  // P10.1.4: base associada/removida/padrão alterada (nesta ou em outra janela) → recarrega já; sem reiniciar o Órbita
  useEffect(() => {
    const f = (e) => { if ((e.detail || {}).event === 'config' || (e.detail || {}).event === 'reconnected') load() }
    window.addEventListener('orbita-obrain', f)
    return () => window.removeEventListener('orbita-obrain', f)
  }, [load])

  const openSettings = () => { dispatch({ type: 'SET_SCREEN', screen: 'settings' }); setTimeout(() => window.dispatchEvent(new CustomEvent('orbita-settings-section', { detail: 'obrain' })), 0) }

  const isGlobal = ui.project === GLOBAL
  const proj = cfg?.projects?.find(p => p.path === ui.project)
  const assoc = isGlobal ? (cfg?.global_base_id ? { base_id: cfg.global_base_id, project_id: '' } : null) : proj?.association
  const name = isGlobal ? 'Órbita Brain (global)' : `${proj?.name || 'Projeto'} Brain`
  const tab = TABS.some(t => t[0] === ui.tab) && !(isGlobal && (ui.tab === 'prompts' || ui.tab === 'evidencias')) ? ui.tab : 'chat'
  const tabs = TABS.filter(([id]) => !(isGlobal && (id === 'prompts' || id === 'evidencias')))
  const needPick = !ui.chosen || (!isGlobal && !proj)

  return (
    <div className={'scr' + (active ? ' on' : '')} id="obrain" data-testid="obrain-screen">
      {denied ? <div className="pad"><div className="st-msg err" role="status">{denied}</div></div> : !cfg ? <div className="pad st-row-desc">Carregando…</div> : needPick ? <BrainPicker cfg={cfg} /> : (
        <div className="ob-layout">
          <main className="ob-main">
            <header className="ob-head">
              <div className="ob-title">
                <button className="ob-iconbtn" data-testid="ob-sbtoggle" onClick={() => dispatch({ type: isMobile ? 'SIDEBAR_TOGGLE' : 'SET_SIDEBAR' })}
                  aria-label={isMobile ? 'Abrir menu' : 'Recolher ou expandir a barra lateral'} title={isMobile ? 'Menu' : 'Recolher/expandir barra lateral'}>☰</button>
                <Icon name="brain" /> <span className="ob-title-name"><b data-testid="ob-title">{name}</b>
                {proj && <BrainBadges {...brainTabCounts(runs.byProject, state.tabs, state.tabOrder, proj)} pending={pendingCount(pend, runs, proj.path)} testid="ob-head"
                  onPending={() => { obrainSet({ tab: 'chat' }); focusPending(proj.path) }} />}</span>
                <span className="ob-badge ob-brain-tag">Brain · permanente</span></div>
              <div className="ob-head-r"><GitBadge baseId={assoc?.base_id} onClick={() => obrainSet({ tab: 'kb' })} />
                <button className="ob-link" onClick={() => obrainSet({ tab: 'instr' })} data-testid="ob-open-instr">Instruções</button>
                {!assoc && <button className="ob-link" onClick={openSettings}>configurar base</button>}
                <button className="ob-iconbtn" onClick={openSettings} aria-label="Configurar bases" title="Configurar bases"><Icon name="settings" /></button></div>
            </header>
            {proj && !proj.available && <LocateBar project={proj.path} onDone={load} />}
            <nav className="ob-tabs" role="tablist" aria-label="Seções do Brain">
              {tabs.map(([id, label]) => <button key={id} role="tab" aria-selected={tab === id} className={tab === id ? 'on' : ''} onClick={() => obrainSet({ tab: id })} data-testid={`ob-tab-${id}`}>{label}</button>)}
            </nav>
            <select className="txt ob-tabs-select" value={tab} onChange={e => obrainSet({ tab: e.target.value })} aria-label="Seção do Brain" data-testid="ob-tabs-select">
              {tabs.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
            </select>
            {flash && <div className="st-msg ok" role="status">{flash}</div>}
            <div className={'ob-content' + (tab === 'chat' ? ' ob-content-chat' : '')} key={ui.project + tab + (tab === 'chat' ? '' : tick)}>
              {tab === 'chat' && <ObrainChat project={ui.project} projectName={name} engines={cfg.engines} defaultEngine={cfg.default_engine}
                onSaved={(m) => { setTick(t => t + 1); if (typeof m === 'string') { setFlash(m); setTimeout(() => setFlash(''), 3500) } }} />}
              {tab === 'kb' && <ObrainKnowledge project={ui.project} baseId={assoc?.base_id} projectId={assoc?.project_id} isGlobal={isGlobal} />}
              {tab === 'prompts' && <ObrainPrompts project={ui.project} projectName={proj?.name || ''} />}
              {tab === 'evidencias' && <ObrainEvidencias project={ui.project} />}

              {tab === 'mensagens' && <ObrainMensagens project={ui.project} />}
              {tab === 'decisions' && <ObrainMemory project={ui.project} kinds={DEC} title="Decisões registradas" />}
              {tab === 'pending' && <ObrainMemory project={ui.project} kinds={PEN} title="Pendências" />}
              {tab === 'session' && <ObrainSession project={ui.project} onSaved={() => setTick(t => t + 1)} />}
              {tab === 'memory' && <ObrainMemory project={ui.project} kinds={MEM} title="Memória estruturada" defaultKind="hypothesis" />}
              {tab === 'instr' && <ObrainInstructions project={ui.project} projectName={name} />}
            </div>
          </main>
        </div>)}
    </div>
  )
}
