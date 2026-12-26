// P10.1.7 — seção BRAINS da barra lateral única. Os Brains vêm do cadastro persistente (não das abas abertas):
// "Lowtax Brain" aparece mesmo sem nenhuma aba do Lowtax. Clicar abre o Brain (conversa, conhecimento, prompts…) sem criar aba de execução.
import React, { useEffect, useMemo, useState } from 'react'
import Icon from '../Icon'
import { useApp } from '../../context/AppContext'
import { GLOBAL } from './obrainApi'
import { obrainSet, refreshBrainCfg, useBrainCfg, useObrain } from './obrainStore'
import { useExecRuns, loadRuns } from './execStore'
import { brainIndicators } from '../../utils/sidebarModes'

const norm = (s) => (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')

// `full` (P10.1.36, modo Brain): lista sempre aberta, com indicadores discretos (execuções ativas / relatórios aguardando) e o bloco do Brain selecionado.
export default function SidebarBrains({ onNavigate, externalQuery = '', full = false }) {
  const { state, dispatch } = useApp()
  const ui = useObrain()
  const { cfg, denied } = useBrainCfg()
  const [q, setQ] = useState('')
  const nTabs = (state.tabOrder || []).length
  const runs = useExecRuns()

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

  const query = norm((q || externalQuery).trim())
  const items = useMemo(() => {
    const list = [{ key: GLOBAL, path: GLOBAL, name: 'Brain global', global: true, active: !!cfg?.global_active, available: true, association: cfg?.global_base_id ? {} : null }]
    for (const p of cfg?.projects || []) list.push({ ...p, global: false })
    return query ? list.filter(i => norm(i.name).includes(query) || (i.global && 'global'.includes(query))) : list
  }, [cfg, query])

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
            <input className="sb-brains-q" value={q} onChange={e => setQ(e.target.value)} placeholder="Buscar Brain…" aria-label="Buscar Brain pelo nome do projeto" data-testid="sb-brains-q" />
          )}
          <div className={'sb-brains-list' + (full ? ' full' : '')} role="list">
            {items.map(it => {
              const sel = onScreen && ui.project === it.path
              const ind = full && !it.global ? brainIndicators(runs.byProject, runs.keyMap, it.path) : null
              return (
                <button key={it.key} role="listitem" type="button" className={'sb-brain' + (sel ? ' on' : '')} aria-current={sel ? 'page' : undefined}
                  onClick={() => select(it)} title={it.global ? 'Brain global' : (it.available ? it.path : `${it.path} — pasta indisponível neste computador`)} data-testid="sb-brain">
                  <Icon name="brain" size="sm" />
                  <span className="sb-brain-name">{it.global ? 'Brain global' : `${it.name} Brain`}</span>
                  {ind && ind.active > 0 && <span className="sb-brain-ind run" title={`${ind.active} execução(ões) ativa(s)`} data-testid="sb-brain-runs">{ind.active}</span>}
                  {ind && ind.awaiting > 0 && <span className="sb-brain-ind rep" title={`${ind.awaiting} relatório(s) aguardando análise`} data-testid="sb-brain-reports">{ind.awaiting}</span>}
                  {it.active && <span className="sb-brain-dot" title="Brain respondendo" data-testid="sb-brain-active" />}
                  {!it.global && !it.available && <span className="sb-brain-off" title="Pasta indisponível neste computador">⌀</span>}
                  {!it.global && !it.association && <span className="sb-brain-nobase" title="Sem base associada" />}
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
    </div>
  )
}
