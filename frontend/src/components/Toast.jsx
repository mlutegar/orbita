import React from 'react'
import { useApp } from '../context/AppContext'

export default function Toast() {
  const { state, dispatch } = useApp()
  const { toastKey, tabs } = state

  if (!toastKey) return null

  const tb = tabs[toastKey]
  if (!tb) return null

  function toastGo() {
    const k = toastKey
    dispatch({ type: 'SET_TOAST_KEY', key: null })
    if (k) dispatch({ type: 'SWITCH_TAB', key: k })
  }

  return (
    <div className="toast on" onClick={toastGo}>
      <div className="tmsg">{'⚠ ' + tb.name + ' precisa da sua permissão'}</div>
      <div className="tgo">Abrir ›</div>
    </div>
  )
}
