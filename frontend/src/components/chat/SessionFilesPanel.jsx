import React, { useState } from 'react'
import { useApp } from '../../context/AppContext'
import { useUiActions } from '../../context/UiActionsContext'
import { T } from '../../api'

export default function SessionFilesPanel() {
  const { state } = useApp()
  const { invoke } = useUiActions()
  const { activeKey, tabs } = state
  const activeTab = activeKey ? tabs[activeKey] : null
  const files = activeTab?.sessionFiles || []
  const [collapsed, setCollapsed] = useState(false)

  if (!files.length) return null

  return (
    <div className="session-files-panel">
      <button
        className="session-files-header"
        onClick={() => setCollapsed(c => !c)}
        title={collapsed ? 'Expandir arquivos da sessão' : 'Recolher'}
      >
        📁 Arquivos desta sessão ({files.length})
        <span style={{ marginLeft: 'auto', fontSize: '10px', opacity: .7 }}>{collapsed ? '▼' : '▲'}</span>
      </button>
      {!collapsed && (
        <div className="session-files-list">
          {files.map((f, i) => {
            const downloadUrl = `/api/download?key=${encodeURIComponent(activeKey)}&path=${encodeURIComponent(f.path)}&t=${encodeURIComponent(T)}`
            const isEdit = f.tool === 'Edit' || f.tool === 'MultiEdit' || f.tool === 'str_replace_editor'
            const icon = f.isPlan ? '📋' : (isEdit ? '✏️' : '📄')
            return (
              <div key={i} className={'session-file-row' + (f.isPlan ? ' session-file-plan' : '')}>
                <span className="session-file-icon">{icon}</span>
                <span
                  className="session-file-name"
                  title={f.path}
                  onClick={() => invoke('openFilePreview', f.path, activeKey, f.name)}
                >
                  {f.name}
                </span>
                <a
                  href={downloadUrl}
                  download={f.name}
                  className="session-file-dl"
                  title="Baixar"
                >⬇</a>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
