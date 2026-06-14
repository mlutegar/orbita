import React from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'

export default function PermissionPanel() {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const activeTab = activeKey ? tabs[activeKey] : null

  if (!activeTab || !activeTab.permId) return <div className="perm" />

  function answer(ok) {
    if (!activeTab || !activeTab.permId) return
    api('/api/permission', { id: activeTab.permId, allow: ok })
    const it = { type: 'sys', text: ok ? '✓ Aprovado' : '✗ Negado' }
    const updated = { ...activeTab, permId: null, items: [...(activeTab.items || []), it] }
    dispatch({ type: 'UPSERT_TAB', tab: updated })
  }

  return (
    <div className="perm on">
      <div className="q">{'O Claude quer usar: ' + activeTab.permName}</div>
      <div className="d">{activeTab.permSummary || ''}</div>
      <div className="btns">
        <button className="ok" onClick={() => answer(true)}>✓ APROVAR</button>
        <button className="no" onClick={() => answer(false)}>✗ NEGAR</button>
      </div>
    </div>
  )
}
