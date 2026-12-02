import React from 'react'
import { useApp } from '../../context/AppContext'
import Icon from '../Icon'

/** Abas "Arquivos · <projeto>" na sidebar (e no drawer do celular). */
export function SidebarFileTabs({ onNavigate }) {
  const { state, dispatch } = useApp()
  const entries = Object.entries(state.fileTabs || {})
  if (!entries.length) return null
  return (
    <div className="ft-section" data-testid="sidebar-file-tabs">
      <div className="ft-label">Arquivos</div>
      {entries.map(([project, t]) => {
        const on = state.screen === 'files' && state.activeFilesProject === project
        return (
          <div key={project} className={'ft-row' + (on ? ' on' : '')} data-testid="file-tab" title={project}
            onClick={() => { dispatch({ type: 'FILES_OPEN', project, name: t.name }); onNavigate?.() }}>
            <span className="ft-ico"><Icon name="folder-open" /></span>
            <span className="ft-name">Arquivos · {t.name}</span>
            <button className="ft-x" aria-label={`Fechar Arquivos · ${t.name}`} onClick={e => { e.stopPropagation(); dispatch({ type: 'FILES_CLOSE', project }) }}><Icon name="x" /></button>
          </div>
        )
      })}
    </div>
  )
}

/** Chips das abas "Arquivos" na barra de abas de cima. */
export function BarFileTabs() {
  const { state, dispatch } = useApp()
  const entries = Object.entries(state.fileTabs || {})
  return entries.map(([project, t]) => {
    const on = state.screen === 'files' && state.activeFilesProject === project
    return (
      <div key={'files:' + project} className={'tab ft-chip' + (on ? ' active' : '')} data-testid="bar-file-tab" title={project}
        onClick={() => dispatch({ type: 'FILES_OPEN', project, name: t.name })}>
        <Icon name="folder-open" />
        <span className="truncate max-w-[9rem]">Arquivos · {t.name}</span>
        <button className="ft-x" aria-label={`Fechar Arquivos · ${t.name}`} onClick={e => { e.stopPropagation(); dispatch({ type: 'FILES_CLOSE', project }) }}><Icon name="x" /></button>
      </div>
    )
  })
}
