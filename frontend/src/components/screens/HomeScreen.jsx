// P10.1.25 (parte A) — tela inicial: escolha entre Abas (sessões Claude Code) e Brain (gestão de projetos).
// Só lê estado que o cliente já tem (abas do SSE, cadastro de Brains e execuções já carregadas): sem requisições novas além do aviso de versão.
import React, { useEffect, useMemo } from 'react'
import { House, LayoutGrid } from 'lucide-react'
import { useApp } from '../../context/AppContext'
import Icon from '../Icon'
import TabTag, { tagRest } from '../TabTag'
import useIsMobile from '../../hooks/useIsMobile'
import useUpdate from '../../hooks/useUpdate'
import { refreshBrainCfg, useBrainCfg, useObrain, obrainSet } from '../obrain/obrainStore'
import { useExecRuns } from '../obrain/execStore'
import { abasTarget } from '../../utils/startScreen'
import { tabsSummary, brainSummary, recentTabs, recentBrains } from '../../utils/homeSummary'
import { haptic } from '../../utils/haptics'

const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`

export default function HomeScreen({ active }) {
  const { state, dispatch } = useApp()
  const isMobile = useIsMobile()
  const ui = useObrain()
  const { cfg, denied } = useBrainCfg()
  const runs = useExecRuns()
  const { st: upd } = useUpdate()
  useEffect(() => { if (active) refreshBrainCfg() }, [active])

  const tabsSum = useMemo(() => tabsSummary(state.tabs, state.tabOrder), [state.tabs, state.tabOrder])
  const brainSum = useMemo(() => brainSummary(runs.byProject), [runs])
  const tabsRecent = useMemo(() => recentTabs(state.tabs, state.tabOrder, state.activeKey), [state.tabs, state.tabOrder, state.activeKey])
  const brainsRecent = useMemo(() => recentBrains(cfg, ui), [cfg, ui])

  const go = (screen) => { haptic(); dispatch({ type: 'SET_SCREEN', screen }) }
  const openAbas = () => go(abasTarget({ lastAbasScreen: state.lastAbasScreen, activeKey: state.activeKey, tabs: state.tabs }))
  const openTab = (key) => { haptic(); dispatch({ type: 'SWITCH_TAB', key }) }
  const openBrain = (path) => { haptic(); if (path) obrainSet({ project: path, tab: 'chat' }); dispatch({ type: 'SET_SCREEN', screen: 'obrain' }) }
  const openUpdates = () => { dispatch({ type: 'SET_SCREEN', screen: 'settings' }); setTimeout(() => window.dispatchEvent(new CustomEvent('orbita-settings-section', { detail: 'atualizacoes' })), 0) }

  const abasInfo = [
    tabsSum.open ? plural(tabsSum.open, 'aba aberta', 'abas abertas') : 'Nenhuma aba aberta',
    tabsSum.running ? plural(tabsSum.running, 'em execução', 'em execução') : '',
    tabsSum.waiting ? plural(tabsSum.waiting, 'aguardando autorização', 'aguardando autorização') : '',
  ].filter(Boolean)
  const brainInfo = [
    brainSum.active ? plural(brainSum.active, 'execução ativa', 'execuções ativas') : '',
    brainSum.awaiting ? plural(brainSum.awaiting, 'relatório aguardando análise', 'relatórios aguardando análise') : '',
  ].filter(Boolean)
  const newVersion = upd && upd.supported && upd.local !== false && upd.available ? upd.available.version : null
  const hasRecents = tabsRecent.length > 0 || (!denied && brainsRecent.length > 0)

  return (
    <div className={`scr${active ? ' on' : ''}`} id="home-scr" data-testid="home-screen">
      <div className="home-wrap">
        <header className="home-top">
          {isMobile && <button type="button" className="home-iconbtn" data-testid="home-drawer" onClick={() => dispatch({ type: 'SIDEBAR_TOGGLE' })} aria-label="Abrir menu" title="Menu"><Icon name="menu" /></button>}
          <House size={18} aria-hidden="true" />
          <span className="home-brand">Órbita</span>
        </header>
        <h1 className="home-h1">O que você quer abrir?</h1>
        <div className="home-choices" role="group" aria-label="Escolha o modo">
          <button type="button" className="home-choice" data-testid="home-abas" onClick={openAbas}>
            <span className="home-choice-ic"><LayoutGrid size={26} aria-hidden="true" /></span>
            <span className="home-choice-txt">
              <span className="home-choice-title">Abas</span>
              <span className="home-choice-sub">Sessões do Claude Code</span>
              <span className={`home-choice-info${tabsSum.waiting ? ' attn' : ''}`} data-testid="home-abas-info">{abasInfo.join(' · ')}</span>
            </span>
          </button>
          {!denied && (
            <button type="button" className="home-choice" data-testid="home-brain" onClick={() => openBrain(null)}>
              <span className="home-choice-ic"><Icon name="brain" size={26} /></span>
              <span className="home-choice-txt">
                <span className="home-choice-title">Brain</span>
                <span className="home-choice-sub">Gestão de projetos</span>
                {brainInfo.length > 0 && <span className={`home-choice-info${brainSum.awaiting ? ' attn' : ''}`} data-testid="home-brain-info">{brainInfo.join(' · ')}</span>}
              </span>
            </button>
          )}
        </div>
        {hasRecents && (
          <section className="home-recents" aria-label="Recentes" data-testid="home-recents">
            {tabsRecent.length > 0 && (
              <div className="home-col">
                <h2 className="home-h2">Abas recentes</h2>
                <ul>{tabsRecent.map(t => (
                  <li key={t.key}><button type="button" className="home-link" data-testid="home-recent-tab" onClick={() => openTab(t.key)}>
                    <span className={`home-dot${t.waiting ? ' wait' : t.busy ? ' busy' : ''}`} aria-hidden="true" />
                    <span className="home-link-name"><TabTag name={t.name} />{tagRest(t.name)}</span>{t.project && t.project !== t.name && <span className="home-link-sub">{t.project}</span>}
                  </button></li>
                ))}</ul>
              </div>
            )}
            {!denied && brainsRecent.length > 0 && (
              <div className="home-col">
                <h2 className="home-h2">Brains recentes</h2>
                <ul>{brainsRecent.map(b => (
                  <li key={b.path}><button type="button" className="home-link" data-testid="home-recent-brain" onClick={() => openBrain(b.path)}>
                    <Icon name="brain" size={14} /><span className="home-link-name">{b.name}</span>{b.off && <span className="home-link-sub">pasta indisponível aqui</span>}
                  </button></li>
                ))}</ul>
              </div>
            )}
          </section>
        )}
        {newVersion && (
          <p className="home-notice" data-testid="home-update">Órbita {newVersion} disponível. <button type="button" className="home-textbtn" onClick={openUpdates}>Ver em Atualizações</button></p>
        )}
      </div>
    </div>
  )
}
