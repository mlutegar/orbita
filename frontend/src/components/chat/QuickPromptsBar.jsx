import React from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'

export default function QuickPromptsBar() {
  const { state, dispatch } = useApp()
  const { quickPrompts, activeKey, tabs } = state

  function sendText(text) {
    const activeTab = activeKey ? tabs[activeKey] : null
    if (!activeTab) return
    if (activeTab.busy) {
      const it = { type: 'sys', text: '(aguarde a resposta atual desta aba)' }
      dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, items: [...(activeTab.items || []), it] } })
      return
    }
    api('/api/send', { text, path: activeTab.path })
  }

  if (!quickPrompts.length) return <div className="quick" />

  return (
    <div className="quick">
      {quickPrompts.map((p, i) => (
        <button key={i} onClick={() => sendText(p)}>
          {p.length > 22 ? p.slice(0, 21) + '…' : p}
        </button>
      ))}
    </div>
  )
}
