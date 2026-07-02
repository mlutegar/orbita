import React from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'

export default function QuickPromptsBar() {
  const { state, dispatch } = useApp()
  const { quickPrompts, activeKey, tabs } = state
  const activeTab = activeKey ? tabs[activeKey] : null

  // Prompts específicos do projeto sobrescrevem os globais se definidos
  const projectPrompts = activeTab?.projectQuickPrompts || []
  const prompts = projectPrompts.length > 0 ? projectPrompts : quickPrompts

  function sendText(text) {
    if (!activeTab) return
    if (activeTab.busy) {
      const it = { type: 'sys', text: '(aguarde a resposta atual desta aba)' }
      dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, items: [...(activeTab.items || []), it] } })
      return
    }
    api('/api/send', { key: activeKey, text })
  }

  if (!prompts.length) return <div className="quick" />

  return (
    <div className="quick">
      {projectPrompts.length > 0 && (
        <span className="quick-project-badge" title="Prompts deste projeto">📌</span>
      )}
      {prompts.map((p, i) => (
        <button key={i} onClick={() => sendText(p)} title={p}>
          {p.length > 22 ? p.slice(0, 21) + '…' : p}
        </button>
      ))}
    </div>
  )
}
