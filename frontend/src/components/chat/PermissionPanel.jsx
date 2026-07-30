import React from 'react'
import { useApp } from '../../context/AppContext'
import { useApiAction } from '../../hooks/useApiAction'
import PermissionButtons from './PermissionButtons'

export default function PermissionPanel() {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const activeTab = activeKey ? tabs[activeKey] : null

  // noRetry: permissão não pode ser disparada duas vezes no servidor
  const { run: runPermission, loading } = useApiAction(
    '/api/permission', null,
    { noRetry: true }
  )

  if (!activeTab || !activeTab.permId) return <div className="perm" />

  async function answer(ok) {
    if (!activeTab?.permId || loading) return
    try {
      await runPermission({ id: activeTab.permId, allow: ok })
      const it = { type: 'sys', text: ok ? '✓ Aprovado' : '✗ Negado' }
      const updated = { ...activeTab, permId: null, items: [...(activeTab.items || []), it] }
      dispatch({ type: 'UPSERT_TAB', tab: updated })
    } catch {
      dispatch({
        type: 'SET_FLASH',
        flash: { text: '⚠ Falha ao responder permissão — tente de novo', kind: 'err', duration: 3000 },
      })
    }
  }

  return (
    <PermissionButtons
      permId={activeTab.permId}
      permName={activeTab.permName}
      permSummary={activeTab.permSummary}
      onAnswer={answer}
      loading={loading}
    />
  )
}
