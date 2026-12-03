import React, { useEffect, useMemo, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { apiFetch, api } from '../../api'
import { useUiActions } from '../../context/UiActionsContext'
import useIsMobile from '../../hooks/useIsMobile'
import OrbitaIcon from '../OrbitaIcon'
import Icon from '../Icon'
import QpIcon from '../QpIcon'
import { visibleCards } from '../../utils/quickPrompts'
import { runQuickCard } from './QuickPromptsBar'
import { deriveModelHeader } from '../../utils/model'
import { sessionTitle, recentSessions, formatSessionDate } from '../../utils/emptyChat'

/**
 * P55: estado vazio da aba nova (antes da primeira mensagem): ícone do Órbita, nome do projeto
 * + caminho, modelo atual (clicável), até 4 Quick Prompts e as 3 sessões mais recentes do projeto.
 */
export default function EmptyChat() {
  const { state, dispatch } = useApp()
  const { invoke } = useUiActions()
  const isMobile = useIsMobile()
  const { activeKey, tabs, quickPrompts } = state
  const tab = activeKey ? tabs[activeKey] : null
  const path = tab?.path || ''
  const [sessions, setSessions] = useState(null)
  const [opening, setOpening] = useState(null)

  useEffect(() => {
    if (!path) return undefined
    let cancelled = false
    apiFetch(`/api/sessions?path=${encodeURIComponent(path)}`)
      .then(r => r.json())
      .then(d => { if (!cancelled) setSessions(d.sessions || []) })
      .catch(() => { if (!cancelled) setSessions([]) })
    return () => { cancelled = true }
  }, [path])

  const cards = useMemo(() => visibleCards(quickPrompts, { isMobile, path }).slice(0, 4), [quickPrompts, isMobile, path])
  const recent = useMemo(() => recentSessions(sessions, activeKey, 3), [sessions, activeKey])

  if (!tab) return null
  const provider = tab.backend || state.backend || 'claude'
  const modelName = provider === 'antigravity'
    ? String(state.geminiModel || 'Gemini').replace('gemini-', 'Gemini ').replace(/-/g, ' ')
    : provider === 'codex' ? 'Codex'
      : deriveModelHeader(tab, state.claudeModel, provider, []).currentModelName
  const projectName = tab.projectName || tab.folderName || tab.name || 'Projeto'

  async function resume(key) {
    setOpening(key)
    try {
      await api('/api/sessions/open', { key })
      dispatch({ type: 'SET_SCREEN', screen: 'chat' })
    } catch {
      dispatch({ type: 'SET_FLASH', flash: { text: 'Não foi possível abrir a sessão', kind: 'err', duration: 4000 } })
    }
    setOpening(null)
  }

  return (
    <div className="empty-chat" data-testid="empty-chat">
      <OrbitaIcon size={40} style={{ color: 'var(--purple)' }} title="Órbita" />
      <div className="empty-chat-name" data-testid="empty-project">{projectName}</div>
      {path && <div className="empty-chat-path" title={path}>{path}</div>}
      <button
        className="empty-chat-model" data-testid="empty-model"
        onClick={() => invoke('openModelMenu')} title="Trocar modelo"
      >
        <Icon name="diamond" size="sm" /> {modelName} <Icon name="chevron-down" size="sm" />
      </button>

      {cards.length > 0 && (
        <div className="empty-chat-cards" data-testid="empty-qp">
          {cards.map(c => (
            <button
              key={c.id} className="empty-chat-card" title={(c.text || '').slice(0, 300)}
              onClick={() => runQuickCard(c, { activeKey, busy: !!tab.busy, dispatch })}
            >
              <QpIcon name={c.icon} size="sm" />
              <span className="empty-chat-card-name">{c.name}</span>
              <span className="empty-chat-card-text">{(c.text || '').replace(/\s+/g, ' ').slice(0, 70)}</span>
            </button>
          ))}
        </div>
      )}

      {recent.length > 0 && (
        <div className="empty-chat-recent" data-testid="empty-sessions">
          <div className="empty-chat-recent-head">
            <span>Continuar uma conversa anterior</span>
            <button className="empty-chat-all" onClick={() => dispatch({ type: 'SET_SCREEN', screen: 'session_history' })}>ver todas</button>
          </div>
          {recent.map(s => (
            <button key={s.key} className="empty-chat-session" disabled={opening === s.key} onClick={() => resume(s.key)}>
              <span className="empty-chat-session-title">{sessionTitle(s)}</span>
              <span className="empty-chat-session-date">{formatSessionDate(s.last_active || s.created_at)}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
