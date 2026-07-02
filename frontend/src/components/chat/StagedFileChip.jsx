import React from 'react'
import { useApp } from '../../context/AppContext'

function fileIcon(name, type) {
  if (!name) return '📎'
  if (type?.startsWith('image/')) return '🖼️'
  if (type === 'application/pdf' || name.endsWith('.pdf')) return '📄'
  if (name.match(/\.(js|ts|jsx|tsx|py|rb|go|java|c|cpp|cs|rs|swift)$/i)) return '💻'
  if (name.match(/\.(json|yaml|yml|toml|xml|env)$/i)) return '⚙️'
  if (name.match(/\.(md|txt|log)$/i)) return '📝'
  return '📎'
}

function formatSize(bytes) {
  if (!bytes) return ''
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

export default function StagedFileChip() {
  const { state, dispatch } = useApp()
  const { stagedFile } = state

  function clearStagedFile() {
    dispatch({ type: 'SET_STAGED_FILE', file: null })
  }

  if (!stagedFile) return <div className="filechip" />

  const icon = fileIcon(stagedFile.name, stagedFile.type)
  const size = formatSize(stagedFile.size)
  const tooBig = stagedFile.size > 10 * 1024 * 1024

  return (
    <div className={'filechip on' + (tooBig ? ' filechip--warn' : '')}>
      <span className="chipname" title={stagedFile.name}>
        {icon + ' ' + stagedFile.name}
        {size && <span className="chipsize"> · {size}</span>}
        {tooBig && <span className="chipwarn"> ⚠️ arquivo grande</span>}
      </span>
      <button className="chipdel" onClick={clearStagedFile}>✕ remover</button>
    </div>
  )
}
