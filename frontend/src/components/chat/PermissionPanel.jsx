import React from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'
import PermissionButtons from './PermissionButtons'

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
    <PermissionButtons
      permId={activeTab.permId}
      permName={activeTab.permName}
      permSummary={activeTab.permSummary}
      onAnswer={answer}
    />
  )
}
