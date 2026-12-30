// P10.1.7 — seção BRAINS da barra lateral única. Os Brains vêm do cadastro persistente (não das abas abertas):
// "Lowtax Brain" aparece mesmo sem nenhuma aba do Lowtax. Clicar abre o Brain (conversa, conhecimento, prompts…) sem criar aba de execução.
import React, { useEffect, useMemo, useRef, useState } from 'react'
import { AppWindow } from 'lucide-react'
import Icon from '../Icon'
import { useApp } from '../../context/AppContext'
import { GLOBAL } from './obrainApi'
import { obrainSet, refreshBrainCfg, useBrainCfg, useObrain } from './obrainStore'
import { useExecRuns, loadRuns } from './execStore'
import BrainTabs from './BrainTabs'
import { countTabs, indicatorLabels, projectPaths } from '../../utils/brainTabs'
import { brainIndicators, orderBrains, brainSignals, BRAIN_ORDERS } from '../../utils/sidebarModes'

const ORDER_KEY = 'orbita.brainOrder'
const ORDER_LABEL = { ativos: 'Ativos primeiro', recentes: 'Recentes', az: 'A–Z' }
const readOrder = () => { try { const v = localStorage.getItem(ORDER_KEY); return BRAIN_ORDERS.includes(v) ? v : 'ativos' } catch { return 'ativos' } }

const norm = (s) => (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')

// `full` (P10.1.36, modo Brain): lista sempre aberta, com indicadores discretos (verde: ativas agora; cinza: interrompidas; laranja: relatórios aguardando) e o bloco do Brain selecionado.
export default function SidebarBrains({ onNavigate, externalQuery = '', full = false }) {
  const { state, dispatch } = useApp()
  const ui = useObrain()
  const { cfg, denied } = useBrainCfg()
  const [q, setQ] = useState('')
  const nTabs = (state.tabOrder || []).length
  const runs = useExecRuns()
  const [order, setOrder] = useState(readOrder)
  const [rank, setRank] = useState(null)        // chaves na ordem congelada: só muda ao abrir, ao trocar a opção e ao trocar de modo (montagem)
  const listRef = useRef(null)
  const live = useRef({})
  live.current = { cfg, runs, tabs: state.tabs }

  useEffect(() => { refreshBrainCfg() }, [nTabs])
  useEffect(() => {
    const f = (e) => {
      const ev = (e.detail || {}).event
      if (ev === 'config' || ev === 'reconnected' || ev === 'run_end' || ev === 'run_start' || ev === 'done') refreshBrainCfg({ force: true })
    }
    window.addEventListener('orbita-obrain', f)
    const vis = () => { if (document.visibilityState === 'visible') refreshBrainCfg() }
    document.addEventListener('visibilitychange', vis)
    return () => { window.removeEventListener('orbita-obrain', f); document.removeEventListener('visibilitychange', vis) }
  }, [])

  useEffect(() => {          // modo Brain: uma leitura (com cache) das execuções de cada Brain, para os indicadores
    if (!full || !cfg) return
    const h = setTimeout(() => { for (const p of cfg.projects || []) if (p.path) loadRuns(p.path) }, 250)
    return () => clearTimeout(h)
  }, [full, cfg])

  const cfgReady = !!cfg
  useEffect(() => {
    if (!cfgReady) return
    const { cfg: c, runs: r, tabs } = live.current
    const all = [{ key: GLOBAL, path: GLOBAL, name: 'Brain global', global: true }, ...(c.projects || []).map(p => ({ ...p, global: false }))]
    const sorted = orderBrains(all, order, (i) => i.global ? {} : brainSignals(i, { byProject: r.byProject, keyMap: r.keyMap, tabs }))
    setRank(sorted.map(i => i.key))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [order, cfgReady, full])
  useEffect(() => {          // o Brain em uso fica visível ao abrir
    if (!rank) return
    const h = requestAnimationFrame(() => { listRef.current?.querySelector('.sb-brain.on')?.scrollIntoView({ block: 'nearest' }) })
    return () => cancelAnimationFrame(h)
  }, [rank])
  const pickOrder = (v) => { setOrder(v); try { localStorage.setItem(ORDER_KEY, v) } catch { /* sem storage */ } }

  const query = norm((q || externalQuery).trim())
  const items = useMemo(() => {
    const list = [{ key: GLOBAL, path: GLOBAL, name: 'Brain global', global: true, active: !!cfg?.global_active, available: true, association: cfg?.global_base_id ? {} : null }]
    for (const p of cfg?.projects || []) list.push({ ...p, global: false })
    if (rank) { const pos = new Map(rank.map((k, i) => [k, i])); list.sort((a, b) => (pos.has(a.key) ? pos.get(a.key) : 1e9) - (pos.has(b.key) ? pos.get(b.key) : 1e9)) }
    return query ? list.filter(i => norm(i.name).includes(query) || (i.global && 'global'.includes(query))) : list
  }, [cfg, query, rank])

  if (denied || !cfg) return null
  const open = full || ui.sbOpen !== false
  const select = (it) => {
    obrainSet({ project: it.path, tab: 'chat' })
    dispatch({ type: 'SET_SCREEN', screen: 'obrain' })
    onNavigate?.()
  }
  const onScreen = state.screen === 'obrain'

  return (
    <section className="sb-brains" aria-label="Brains" data-testid="sb-brains">
      {full
        ? <div className="sb-brains-head static" data-testid="sb-brains-title"><span className="sb-brains-title">Brains</span><span className="sb-brains-count">{(cfg.projects || []).length + 1}</span></div>
        : <button type="button" className="sb-brains-head" aria-expanded={open} onClick={() => obrainSet({ sbOpen: !open })} data-testid="sb-brains-toggle">
          <span className={'sb-brains-caret' + (open ? ' open' : '')} aria-hidden>›</span>
          <span className="sb-brains-title">Brains</span>
          <span className="sb-brains-count">{(cfg.projects || []).length + 1}</span>
        </button>}
      {open && (
        <div className="sb-brains-body">
          {(cfg.projects || []).length > 3 && (
            <div className="sb-brains-tools">
              <input className="sb-brains-q" value={q} onChange={e => setQ(e.target.value)} placeholder="Buscar Brain…" aria-label="Buscar Brain pelo nome do projeto" data-testid="sb-brains-q" />
              {full && (
                <select className="sb-brains-order" value={order} onChange={e => pickOrder(e.target.value)} aria-label="Ordenar Brains" title="Ordenar" data-testid="sb-brains-order">
                  {BRAIN_ORDERS.map(o => <option key={o} value={o}>{ORDER_LABEL[o]}</option>)}
                </select>
              )}
            </div>
          )}
          <div ref={listRef} className={'sb-brains-list' + (full ? ' full' : '')} role="list">
            {items.map(it => {
              const sel = onScreen && ui.project === it.path
              const ind = full && !it.global ? brainIndicators(runs.byProject, runs.keyMap, it, state.tabs) : null
              const nOpen = full && !it.global ? countTabs(state.tabs, state.tabOrder, it) : 0
              const label = indicatorLabels({ tabs: nOpen, ...ind })
              return (
                <button key={it.key} role="listitem" type="button" className={'sb-brain' + (sel ? ' on' : '')} aria-current={sel ? 'page' : undefined}
                  onClick={() => select(it)} title={it.global ? 'Brain global' : (it.available ? it.path : `${it.path} — pasta indisponível neste computador`)} data-testid="sb-brain">
                  <Icon name="brain" size="sm" />
                  <span className="sb-brain-name">{it.global ? 'Brain global' : `${it.name} Brain`}</span>
                  {nOpen > 0 && <span className="sb-brain-tabs" role="img" title={label.tabs} aria-label={label.tabs} data-testid="sb-brain-tabs"><AppWindow size={12} aria-hidden="true" />{nOpen}</span>}
                  {ind && ind.active > 0 && <span className="sb-brain-ind run" role="img" title={label.run} aria-label={label.run} data-testid="sb-brain-runs">{ind.active}</span>}
                  {ind && ind.interrupted > 0 && <span className="sb-brain-ind halt" role="img" title={label.halted} aria-label={label.halted} data-testid="sb-brain-halted">{ind.interrupted}</span>}
                  {ind && ind.awaiting > 0 && <span className="sb-brain-ind rep" role="img" title={label.report} aria-label={label.report} data-testid="sb-brain-reports">{ind.awaiting}</span>}
                  {it.active && <span className="sb-brain-dot" role="img" title="Brain respondendo" aria-label="Brain respondendo" data-testid="sb-brain-active" />}
                  {!it.global && !it.available && <span className="sb-brain-off" role="img" title="Pasta indisponível neste computador" aria-label="Pasta indisponível neste computador">⌀</span>}
                  {!it.global && !it.association && <span className="sb-brain-nobase" role="img" title="Sem base de conhecimento associada" aria-label="Sem base de conhecimento associada" />}
                </button>
              )
            })}
            {items.length === 0 && <div className="sb-brains-empty">Nenhum Brain encontrado.</div>}
          </div>
          {full && <BrainConversa onNavigate={onNavigate} />}
        </div>
      )}
    </section>
  )
}

/** Modo Brain: o Brain selecionado tem UMA conversa permanente; "Nova sessão" leva à aba Sessão (reinício com confirmação). Não cria conversa nova. */
function BrainConversa({ onNavigate }) {
  const { dispatch } = useApp()
  const ui = useObrain()
  const { cfg } = useBrainCfg()
  const proj = ui.project === GLOBAL ? { name: 'Brain global' } : (cfg?.projects || []).find(p => p.path === ui.project)
  if (!proj) return null
  const go = (tab) => { obrainSet({ project: ui.project, tab }); dispatch({ type: 'SET_SCREEN', screen: 'obrain' }); onNavigate?.() }
  return (
    <div className="sb-conv" role="group" aria-label="Conversa do Brain selecionado" data-testid="sb-brain-conv">
      <div className="sb-conv-h">{ui.project === GLOBAL ? 'Brain global' : `${proj.name} Brain`}</div>
      <button type="button" className={'sb-conv-row' + (ui.tab === 'chat' ? ' on' : '')} onClick={() => go('chat')} data-testid="sb-conv-chat"><Icon name="chat" size="sm" /><span>Conversa permanente</span></button>
      <button type="button" className={'sb-conv-row' + (ui.tab === 'session' ? ' on' : '')} onClick={() => go('session')} data-testid="sb-conv-new" title="Reinicia a sessão do Brain (com confirmação); a conversa e a memória são preservadas"><Icon name="plus" size="sm" /><span>Nova sessão do Brain…</span></button>
      <BrainTabs project={ui.project === GLOBAL ? null : ui.project} paths={ui.project === GLOBAL ? [] : projectPaths(proj)} projects={cfg?.projects} onNavigate={onNavigate} />
    </div>
  )
}
