import React from 'react'
import { useApp } from '../../context/AppContext'
import ProjectFiles from '../files/ProjectFiles'

/** Tela das abas "Arquivos · <projeto>": uma instância (montada) por projeto, só a ativa aparece. */
export default function FilesScreen({ active }) {
  const { state } = useApp()
  const entries = Object.entries(state.fileTabs || {})
  return (
    <div className={'scr' + (active ? ' on' : '')} id="files" style={{ minHeight: 0 }}>
      {entries.map(([project, t]) => (
        <ProjectFiles key={project} project={project} name={t.name} active={active && state.activeFilesProject === project} />
      ))}
    </div>
  )
}
