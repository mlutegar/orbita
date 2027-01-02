// P10.1.36 — barra lateral do modo INÍCIO: atalhos, pendências gerais (clicáveis), recentes e aviso de atualização.
// Só lê o que o cliente já tem (abas do SSE, execuções, lote de sessões, contagem de mensagens). Cada Brain é lido UMA vez ao entrar
// no Início (cache dos stores) e depois atualizado por evento — nenhum polling novo.
import React, { useEffect, useMemo, useState } from 'react'
import { Plus } from 'lucide-react'
import { useApp } from '../context/AppContext'
import Icon from './Icon'
import TabTag, { tagRest } from './TabTag'
import useNav from '../hooks/useNav'
import useIsMobile from '../hooks/useIsMobile'
import { refreshBrainCfg, useBrainCfg, useObrain, obrainSet } from './obrain/obrainStore'
import { useExecRuns, loadRuns } from './obrain/execStore'
import { deriveExecState } from './obrain/execState'
import { loadWrap, closeWrap, useWrapData } from './obrain/wrapStore'
import { loadMsgWaiting, reloadMsgWaiting, useMsgWaiting } from './obrain/msgWaitStore'
import { recentTabs, recentBrains } from '../utils/homeSummary'
import { pendingItems } from '../utils/sidebarModes'
import { haptic } from '../utils/haptics'

const isInterrupted = (run, tab) => deriveExecState(run, null, tab) === 'interrupted'

/** Lote de sessões concluídas (P10.1.32) de todos os Brains. Itens que voltaram a trabalhar/pedir autorização saem na hora. */
export function useAllWrapSuggested(projects, tabs) {
  const data = useWrapData()
  return useMemo(() => {
    const out = []
    for (const p of projects) {
      for (const i of data[p.path]?.items || []) {
        const t = tabs?.[i.tab_key]
        if (i.suggest && !(t && (t.busy || t.permId))) out.push({ ...i, project: p.path, projectName: p.name })
      }
    }
    return out
  }, [data, projects, tabs])
}

/** Pendências gerais do Início (compartilhado pela barra expandida e pela recolhida). Carrega cada Brain uma vez, com cache. */
export function useHomePending() {
  const { state } = useApp()
  const { cfg, denied } = useBrainCfg()
  const runs = useExecRuns()
  const msgWaiting = useMsgWaiting()
  const isMobile = useIsMobile()
  // no celular a barra é uma gaveta: só lê os Brains quando ela está aberta (a Home em si não depende desses dados)
  const visible = !isMobile || state.sidebarOpen
  const projects = useMemo(() => (cfg?.projects || []).filter(p => p.path), [cfg])
  useEffect(() => { refreshBrainCfg() }, [])
  // uma leitura por Brain (stores com cache); adiada para não competir com a primeira pintura
  useEffect(() => {
    if (!visible || denied || !projects.length) return
    const h = setTimeout(() => { for (const p of projects) { loadRuns(p.path); loadWrap(p.path); loadMsgWaiting(p.path) } }, 250)
    const vis = () => { if (document.visibilityState === 'visible') reloadMsgWaiting() }
    const ev = (e) => { if ((e.detail || {}).event === 'reconnected') reloadMsgWaiting() }
    document.addEventListener('visibilitychange', vis); window.addEventListener('orbita-obrain', ev)
    return () => { clearTimeout(h); document.removeEventListener('visibilitychange', vis); window.removeEventListener('orbita-obrain', ev) }
  }, [projects, denied, visible])
  const wrapSuggested = useAllWrapSuggested(projects, state.tabs)
  const items = useMemo(() => pendingItems({
    tabs: state.tabs, tabOrder: state.tabOrder, byProject: runs.byProject, keyMap: runs.keyMap, projects,
    wrapSuggested, msgWaiting: denied ? {} : msgWaiting, isInterrupted,
  }), [state.tabs, state.tabOrder, runs, projects, wrapSuggested, msgWaiting, denied])
  // sem Brain liberado, as pendências de Brain não se aplicam (só as abas)
  const shown = denied ? items.filter(i => i.id === 'waiting') : items
  return { shown, wrapSuggested, denied, cfg }
}

export default function SidebarHome({ onNavigate, updateVersion, onOpenUpdates }) {
  const { state, dispatch } = useApp()
  const { newTab } = useNav()
  const ui = useObrain()
  const { shown, wrapSuggested, denied, cfg } = useHomePending()
  const [wrapOpen, setWrapOpen] = useState(false)
  const [sel, setSel] = useState({})
  const [busy, setBusy] = useState(false)
  const tabsRecent = useMemo(() => recentTabs(state.tabs, state.tabOrder, state.activeKey, 4), [state.tabs, state.tabOrder, state.activeKey])
  const brainsRecent = useMemo(() => recentBrains(cfg, ui, 4), [cfg, ui])

  const openBrain = (path, tab = 'chat') => { haptic(); if (path) obrainSet({ project: path, tab }); dispatch({ type: 'SET_SCREEN', screen: 'obrain' }); onNavigate?.() }
  const openTab = (key) => { haptic(); dispatch({ type: 'SWITCH_TAB', key }); onNavigate?.() }
  const go = (it) => {
    const t = it.target
    if (t.kind === 'tab') openTab(t.key)
    else if (t.kind === 'brain') openBrain(t.project, t.tab)
    else if (t.kind === 'wrap') setWrapOpen(o => !o)
  }
  const picked = wrapSuggested.filter(i => sel[i.run_id] !== false)
  const closeBatch = async () => {
    if (!picked.length || busy) return
    setBusy(true)
    try {
      let closed = 0, skipped = 0
      const byProj = {}
      for (const i of picked) (byProj[i.project] = byProj[i.project] || []).push(i.run_id)
      for (const [project, ids] of Object.entries(byProj)) {
        const r = await closeWrap(project, ids)
        closed += r.closed ?? 0
        skipped += (r.results || []).filter(x => x.result === 'not_eligible').length
      }
      dispatch({ type: 'SET_FLASH', flash: { text: `${closed} sessão(ões) encerrada(s)${skipped ? `; ${skipped} não estavam mais elegíveis e ficaram abertas` : ''}. Nada foi apagado.`, kind: skipped ? 'warn' : 'info', duration: 5000 } })
      setWrapOpen(false); setSel({})
    } finally { setBusy(false) }
  }

  return (
    <div className="sbh" data-testid="sidebar-home">
      <div className="sbh-sec" data-testid="sbh-shortcuts">
        <div className="sbh-h">Atalhos</div>
        <button type="button" className="sbh-row" data-testid="sbh-new-tab" onClick={() => { newTab(); onNavigate?.() }}><Plus size={15} aria-hidden="true" /><span className="sbh-name">Nova aba</span></button>
        {!denied && <button type="button" className="sbh-row" data-testid="sbh-open-brain" onClick={() => openBrain(ui.chosen ? ui.project : null)}><Icon name="brain" size={15} /><span className="sbh-name">Abrir Brain</span></button>}
      </div>

      <div className="sbh-sec" data-testid="sbh-pending">
        <div className="sbh-h">Pendências</div>
        {shown.length === 0 && <div className="sbh-empty" data-testid="sbh-empty">Nada pendente</div>}
        {shown.map(it => (
          <div key={it.id}>
            <button type="button" className={`sbh-row sbh-pend${it.id === 'waiting' ? ' attn' : ''}`} data-testid={`sbh-pend-${it.id}`} data-count={it.count}
              aria-expanded={it.id === 'wrap' ? wrapOpen : undefined} onClick={() => go(it)}>
              <span className="sbh-count">{it.count}</span><span className="sbh-name sbh-wrap">{it.label}</span>
            </button>
            {it.id === 'wrap' && wrapOpen && (
              <div className="sbh-batch" role="group" aria-label="Sessões concluídas" data-testid="sbh-wrap-list">
                {wrapSuggested.map(i => (
                  <label key={i.run_id} className="sbh-batch-row">
                    <input type="checkbox" checked={sel[i.run_id] !== false} onChange={e => setSel({ ...sel, [i.run_id]: e.target.checked })} />
                    <span><b>{i.code}</b> <span className="sbh-sub">{i.projectName}{i.attempt > 1 ? ` · tentativa ${i.attempt}` : ''}{i.warn ? ` · ${i.warn}` : ''}</span></span>
                  </label>
                ))}
                <div className="sbh-note">Cada sessão fecha só a aba do prompt; continua em «Fechadas recentemente» (modo Abas) e pode ser reaberta com a conversa. Nada é apagado.</div>
                <div className="sbh-actions">
                  <button type="button" className="sbh-btn primary" disabled={busy || !picked.length} onClick={closeBatch} data-testid="sbh-wrap-confirm">Fechar {picked.length} sessão(ões)</button>
                  <button type="button" className="sbh-btn" disabled={busy} onClick={() => setWrapOpen(false)} data-testid="sbh-wrap-cancel">Cancelar</button>
                </div>
              </div>
            )}
          </div>
        ))}
      </div>

      {(tabsRecent.length > 0 || (!denied && brainsRecent.length > 0)) && (
        <div className="sbh-sec" data-testid="sbh-recents">
          <div className="sbh-h">Recentes</div>
          {tabsRecent.map(t => (
            <button key={t.key} type="button" className="sbh-row" data-testid="sbh-recent-tab" onClick={() => openTab(t.key)}>
              <span className={`home-dot${t.waiting ? ' wait' : t.busy ? ' busy' : ''}`} aria-hidden="true" /><span className="sbh-name"><TabTag name={t.name} />{tagRest(t.name)}</span>
            </button>
          ))}
          {!denied && brainsRecent.map(b => (
            <button key={b.path} type="button" className="sbh-row" data-testid="sbh-recent-brain" onClick={() => openBrain(b.path)}>
              <Icon name="brain" size={14} /><span className="sbh-name">{b.name}</span>{b.off && <span className="sbh-sub">indisponível aqui</span>}
            </button>
          ))}
        </div>
      )}

      {updateVersion && (
        <div className="sbh-sec sbh-update" data-testid="sbh-update">
          <span>Órbita {updateVersion} disponível.</span> <button type="button" className="home-textbtn" onClick={onOpenUpdates}>Ver em Atualizações</button>
        </div>
      )}
    </div>
  )
}
