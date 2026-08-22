import React, { useState } from 'react'
import { useApp } from '../../context/AppContext'

// Ícone de status do agente
function StatusIcon({ status }) {
  if (status === 'running') return <span className="agent-spinner" aria-label="rodando" />
  if (status === 'done')    return <span className="agent-status-icon done">✓</span>
  if (status === 'error')   return <span className="agent-status-icon error">✗</span>
  return null
}

// Mini-item dentro do bloco expandido
function AgentItem({ item }) {
  const [expanded, setExpanded] = useState(false)

  if (item.type === 'agent_tool') {
    return (
      <div className="agent-item tool">
        <span className="agent-item-icon">🔧</span>
        <span className="agent-item-name">{item.name}</span>
        {item.summary && <span className="agent-item-summary">{item.summary}</span>}
      </div>
    )
  }

  if (item.type === 'agent_text') {
    const LIMIT = 300
    const text = item.text || ''
    const needsExpand = text.length > LIMIT && !expanded
    return (
      <div className="agent-item text">
        <span className="agent-item-icon">💬</span>
        <span className="agent-item-text">
          {needsExpand ? text.slice(0, LIMIT) + '…' : text}
        </span>
        {text.length > LIMIT && (
          <button className="agent-expand-btn" onClick={() => setExpanded(e => !e)}>
            {expanded ? '▲' : '▼'}
          </button>
        )}
      </div>
    )
  }

  return null
}

export default function AgentBlock({ agentId, tabKey }) {
  const { state } = useApp()
  const [open, setOpen] = useState(true)

  const tab = state.tabs[tabKey]
  const agentData = tab?.agents?.[agentId]
  if (!agentData) return null

  const { label, status, items = [] } = agentData
  const toolCount = items.filter(i => i.type === 'agent_tool').length

  return (
    <div className={`agent-block agent-block--${status}`}>
      <button className="agent-block-header" onClick={() => setOpen(o => !o)}>
        <StatusIcon status={status} />
        <span className="agent-block-label">{label}</span>
        {toolCount > 0 && status !== 'running' && (
          <span className="agent-block-count">{toolCount} op.</span>
        )}
        <span className="agent-block-chevron">{open ? '▼' : '▶'}</span>
      </button>

      {open && (
        <div className="agent-block-body">
          {items.length === 0 && status === 'running' && (
            <div className="agent-item-empty">iniciando…</div>
          )}
          {items.map((item, i) => (
            <AgentItem key={i} item={item} />
          ))}
          {status === 'error' && agentData.error && (
            <div className="agent-item error-msg">⚠️ {agentData.error}</div>
          )}
        </div>
      )}
    </div>
  )
}
