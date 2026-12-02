import React, { useState, useEffect, useRef } from 'react'
import { useApp } from '../../context/AppContext'
import { apiFetch } from '../../api'
import Icon from '../Icon'

// ── Utilitário de cópia ──────────────────────────────────────────────────────
function copyText(text) {
  if (navigator.clipboard) {
    navigator.clipboard.writeText(text).catch(() => {})
  } else {
    const el = document.createElement('textarea')
    el.value = text
    document.body.appendChild(el)
    el.select()
    document.execCommand('copy')
    document.body.removeChild(el)
  }
}

// ── Ícone de status ──────────────────────────────────────────────────────────
function StatusIcon({ status }) {
  if (status === 'running') return <span className="agent-spinner" aria-label="rodando" />
  if (status === 'done')    return <span className="agent-status-icon done"><Icon name="check" /></span>
  if (status === 'error')   return <span className="agent-status-icon error"><Icon name="fail" /></span>
  return null
}

// ── Item individual dentro do bloco ─────────────────────────────────────────
function AgentItem({ item }) {
  const [expanded, setExpanded] = useState(false)

  if (item.type === 'agent_tool') {
    return (
      <div className="agent-item tool">
        <span className="agent-item-icon"><Icon name="wrench" /></span>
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
        <span className="agent-item-icon"><Icon name="chat" /></span>
        <span className="agent-item-text">
          {needsExpand ? text.slice(0, LIMIT) + '…' : text}
        </span>
        {text.length > LIMIT && (
          <button className="agent-expand-btn" onClick={() => setExpanded(e => !e)}>
            {expanded ? <Icon name="chevron-up" /> : <Icon name="chevron-down" />}
          </button>
        )}
      </div>
    )
  }

  return null
}

// ── Componente principal ─────────────────────────────────────────────────────
export default function AgentBlock({ agentId, tabKey, depth = 0 }) {
  const { state } = useApp()
  const [open, setOpen] = useState(true)
  const [copied, setCopied] = useState(false)
  const [cancelling, setCancelling] = useState(false)
  const prevStatusRef = useRef(null)

  const tab = state.tabs[tabKey]
  const agentData = tab?.agents?.[agentId]

  // Notificação quando agente conclui em segundo plano (aba não ativa)
  useEffect(() => {
    if (!agentData) return
    const { status } = agentData
    const wasRunning = prevStatusRef.current === 'running'
    const justFinished = wasRunning && (status === 'done' || status === 'error')
    if (justFinished && tabKey !== state.activeKey) {
      const icon = status === 'done' ? 'Concluído' : 'Falhou'
      const label = agentData.label || 'Agente'
      if ('Notification' in window && Notification.permission === 'granted') {
        new Notification(`Agente: ${icon.toLowerCase()}`, { body: label, silent: true })
      }
    }
    prevStatusRef.current = status
  }, [agentData?.status]) // eslint-disable-line react-hooks/exhaustive-deps

  if (!agentData) return null

  const { label, status, items = [], tool_count, file_count, error } = agentData

  // Resumo automático ao concluir
  const summaryParts = []
  const tc = tool_count ?? items.filter(i => i.type === 'agent_tool').length
  const fc = file_count ?? items.filter(i => i.type === 'agent_tool' && i.file_path).length
  if (tc > 0) summaryParts.push(`${tc} op.`)
  if (fc > 0) summaryParts.push(`${fc} arq.`)
  const summary = summaryParts.join(' · ')

  // Texto completo do agente para cópia
  const allText = items
    .filter(i => i.type === 'agent_text')
    .map(i => i.text)
    .join('\n\n')

  const handleCancel = async (e) => {
    e.stopPropagation()
    if (cancelling) return
    setCancelling(true)
    try {
      await apiFetch('/api/agent/cancel', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ agent_id: agentId }),
      })
    } catch (_) {}
    setCancelling(false)
  }

  const handleCopy = (e) => {
    e.stopPropagation()
    copyText(allText || label)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  // Agentes aninhados: filhos que têm este agente como parent
  // (por enquanto não há hierarquia no backend, mas a estrutura suporta)
  const nestedAgentIds = Object.entries(tab?.agents || {})
    .filter(([, a]) => a.parentAgentId === agentId)
    .map(([id]) => id)

  const indentStyle = depth > 0
    ? { marginLeft: depth * 16, borderLeftColor: 'rgb(99 102 241 / 0.4)' }
    : {}

  return (
    <div className={`agent-block agent-block--${status}`} style={indentStyle}>
      {/* Header clicável */}
      <div className="agent-block-header" onClick={() => setOpen(o => !o)} role="button" tabIndex={0}
           onKeyDown={e => e.key === 'Enter' && setOpen(o => !o)}>
        <StatusIcon status={status} />
        <span className="agent-block-label">{label}</span>

        {/* Resumo (só quando concluído) */}
        {status !== 'running' && summary && (
          <span className="agent-block-count">{summary}</span>
        )}

        <div className="agent-block-actions" onClick={e => e.stopPropagation()}>
          {/* Botão copiar resultado */}
          {allText && status !== 'running' && (
            <button className="agent-action-btn" title="Copiar resultado" onClick={handleCopy}>
              {copied ? <Icon name="check" /> : <Icon name="copy" />}
            </button>
          )}
          {/* Botão cancelar (só enquanto roda) */}
          {status === 'running' && (
            <button className="agent-action-btn cancel" title="Cancelar agente"
                    onClick={handleCancel} disabled={cancelling}>
              {cancelling ? '…' : <Icon name="x" />}
            </button>
          )}
        </div>

        <span className="agent-block-chevron">{open ? <Icon name="chevron-down" /> : <Icon name="chevron-right" />}</span>
      </div>

      {/* Corpo expandido */}
      {open && (
        <div className="agent-block-body">
          {items.length === 0 && status === 'running' && (
            <div className="agent-item-empty">iniciando…</div>
          )}
          {items.map((item, i) => (
            <AgentItem key={i} item={item} />
          ))}
          {status === 'error' && error && (
            <div className="agent-item error-msg"><Icon name="warn" /> {error}</div>
          )}
          {/* Agentes aninhados */}
          {nestedAgentIds.map(nid => (
            <AgentBlock key={nid} agentId={nid} tabKey={tabKey} depth={depth + 1} />
          ))}
        </div>
      )}
    </div>
  )
}
