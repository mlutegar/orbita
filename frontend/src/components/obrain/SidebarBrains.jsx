// P10.1.7 — seção BRAINS da barra lateral única. Os Brains vêm do cadastro persistente (não das abas abertas):
// "Lowtax Brain" aparece mesmo sem nenhuma aba do Lowtax. Clicar abre o Brain (conversa, conhecimento, prompts…) sem criar aba de execução.
import React, { useEffect, useMemo, useState } from 'react'
import Icon from '../Icon'
import { useApp } from '../../context/AppContext'
import { GLOBAL } from './obrainApi'
import { obrainSet, refreshBrainCfg, useBrainCfg, useObrain } from './obrainStore'

const norm = (s) => (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')

export default function SidebarBrains({ onNavigate, externalQuery = '' }) {
  const { state, dispatch } = useApp()
  const ui = useObrain()
  const { cfg, denied } = useBrainCfg()
  const [q, setQ] = useState('')
  const nTabs = (state.tabOrder || []).length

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

  const query = norm((q || externalQuery).trim())
  const items = useMemo(() => {
    const list = [{ key: GLOBAL, path: GLOBAL, name: 'Brain global', global: true, active: !!cfg?.global_active, available: true, association: cfg?.global_base_id ? {} : null }]
    for (const p of cfg?.projects || []) list.push({ ...p, global: false })
    return query ? list.filter(i => norm(i.name).includes(query) || (i.global && 'global'.includes(query))) : list
  }, [cfg, query])

  if (denied || !cfg) return null
  const open = ui.sbOpen !== false
  const select = (it) => {
    obrainSet({ project: it.path, tab: 'chat' })
    dispatch({ type: 'SET_SCREEN', screen: 'obrain' })
    onNavigate?.()
  }
  const onScreen = state.screen === 'obrain'

  return (
    <section className="sb-brains" aria-label="Brains" data-testid="sb-brains">
      <button type="button" className="sb-brains-head" aria-expanded={open} onClick={() => obrainSet({ sbOpen: !open })} data-testid="sb-brains-toggle">
        <span className={'sb-brains-caret' + (open ? ' open' : '')} aria-hidden>›</span>
        <span className="sb-brains-title">Brains</span>
        <span className="sb-brains-count">{(cfg.projects || []).length + 1}</span>
      </button>
      {open && (
        <div className="sb-brains-body">
          {(cfg.projects || []).length > 3 && (
            <input className="sb-brains-q" value={q} onChange={e => setQ(e.target.value)} placeholder="Buscar Brain…" aria-label="Buscar Brain pelo nome do projeto" data-testid="sb-brains-q" />
          )}
          <div className="sb-brains-list" role="list">
            {items.map(it => {
              const sel = onScreen && ui.project === it.path
              return (
                <button key={it.key} role="listitem" type="button" className={'sb-brain' + (sel ? ' on' : '')} aria-current={sel ? 'page' : undefined}
                  onClick={() => select(it)} title={it.global ? 'Brain global' : (it.available ? it.path : `${it.path} — pasta indisponível neste computador`)} data-testid="sb-brain">
                  <Icon name="brain" size="sm" />
                  <span className="sb-brain-name">{it.global ? 'Brain global' : `${it.name} Brain`}</span>
                  {it.active && <span className="sb-brain-dot" title="Brain respondendo" data-testid="sb-brain-active" />}
                  {!it.global && !it.available && <span className="sb-brain-off" title="Pasta indisponível neste computador">⌀</span>}
                  {!it.global && !it.association && <span className="sb-brain-nobase" title="Sem base associada" />}
                </button>
              )
            })}
            {items.length === 0 && <div className="sb-brains-empty">Nenhum Brain encontrado.</div>}
          </div>
        </div>
      )}
    </section>
  )
}
