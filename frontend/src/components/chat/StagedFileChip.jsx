import React from 'react'
import { useApp } from '../../context/AppContext'

export default function StagedFileChip() {
  const { state, dispatch } = useApp()
  const { stagedFile } = state

  function clearStagedFile() {
    dispatch({ type: 'SET_STAGED_FILE', file: null })
  }

  if (!stagedFile) return <div className="filechip" />

  return (
    <div className="filechip on">
      <span className="chipname">{'📎 ' + stagedFile.name}</span>
      <button className="chipdel" onClick={clearStagedFile}>✕ remover</button>
    </div>
  )
}
