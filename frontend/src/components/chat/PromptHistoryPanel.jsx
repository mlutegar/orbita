import React, { useState, useMemo } from 'react'
import { useApp } from '../../context/AppContext'
import Icon from '../Icon'

export default function PromptHistoryPanel() {
  const { state, dispatch } = useApp()
  const { activeKey, tabs, promptHistoryOpen } = state
  const activeTab = activeKey ? tabs[activeKey] : null
  const [search, setSearch] = useState('')

  const prompts = useMemo(() => {
    if (!activeTab?.items) return []
    return activeTab.items
      .filter(it => it.type === 'user' && it.text)
      .map((it, idx) => ({ text: it.text, ts: it.ts, idx }))
      .reverse() // mais recentes primeiro
  }, [activeTab?.items])

  const filtered = useMemo(() => {
    if (!search.trim()) return prompts
    const q = search.toLowerCase()
    return prompts.filter(p => p.text.toLowerCase().includes(q))
  }, [prompts, search])

  if (!promptHistoryOpen) return null

  function close() { dispatch({ type: 'SET_PROMPT_HISTORY', open: false }) }

  function resend(text) {
    dispatch({ type: 'SET_PREFILL', text })
    close()
  }

  function copy(text) {
    navigator.clipboard?.writeText(text).catch(() => {})
    dispatch({ type: 'SET_FLASH', flash: { text: 'Copiado', kind: 'ok' } })
  }

  return (
    <div className="prompt-history-panel">
      <div className="prompt-history-backdrop" onClick={close} />
      <div className="prompt-history-sheet">
        {/* Header */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '14px 16px 10px', borderBottom: '1px solid var(--z800)', flexShrink: 0 }}>
          <span style={{ fontWeight: 600, fontSize: 14, color: 'var(--z200)', flex: 1 }}>
            Histórico de prompts
          </span>
          <span style={{ fontSize: 11, color: 'var(--z600)' }}>Ctrl+H</span>
          <button
            onClick={close}
            style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--z500)', fontSize: 18, lineHeight: 1, padding: '2px 4px' }}
          >
            <Icon name="x" />
          </button>
        </div>

        {/* Search */}
        <div style={{ padding: '10px 16px', borderBottom: '1px solid var(--z800)', flexShrink: 0 }}>
          <input
            type="text"
            placeholder="Buscar prompts..."
            value={search}
            onChange={e => setSearch(e.target.value)}
            autoFocus
            style={{
              width: '100%', background: 'var(--z800)', border: '1px solid var(--z700)',
              borderRadius: 8, padding: '8px 12px', fontSize: 13, color: 'var(--z200)',
              outline: 'none', boxSizing: 'border-box',
            }}
            onFocus={e => e.target.style.borderColor = 'var(--z600)'}
            onBlur={e => e.target.style.borderColor = 'var(--z700)'}
          />
        </div>

        {/* List */}
        <div style={{ flex: 1, overflowY: 'auto', padding: '8px 0' }}>
          {filtered.length === 0 && (
            <div style={{ padding: '24px', textAlign: 'center', color: 'var(--z600)', fontSize: 13 }}>
              {search ? 'Nenhum resultado' : 'Nenhum prompt enviado ainda'}
            </div>
          )}
          {filtered.map((p, i) => (
            <div
              key={i}
              style={{ padding: '10px 16px', borderBottom: '1px solid var(--z900)', display: 'flex', gap: 10, alignItems: 'flex-start' }}
              className="hover:bg-zinc-900 transition-colors group"
            >
              <p
                style={{ flex: 1, margin: 0, fontSize: 13, color: 'var(--z300)', lineHeight: 1.5, cursor: 'pointer', wordBreak: 'break-word' }}
                onClick={() => resend(p.text)}
                title="Clique para reenviar"
              >
                {p.text.length > 120 ? p.text.slice(0, 119) + '…' : p.text}
              </p>
              <div style={{ display: 'flex', gap: 6, flexShrink: 0 }}>
                {p.ts && (
                  <span style={{ fontSize: 10, color: 'var(--z700)', alignSelf: 'center' }}>
                    {new Date(p.ts * 1000).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}
                  </span>
                )}
                <button
                  onClick={() => copy(p.text)}
                  title="Copiar"
                  style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--z600)', fontSize: 14, padding: '2px 4px' }}
                  className="opacity-0 group-hover:opacity-100 transition-opacity hover:text-zinc-300"
                >
                  <Icon name="copy" />
                </button>
                <button
                  onClick={() => resend(p.text)}
                  title="Reenviar"
                  style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--z600)', fontSize: 14, padding: '2px 4px' }}
                  className="opacity-0 group-hover:opacity-100 transition-opacity hover:text-zinc-300"
                >
                  <Icon name="undo" />
                </button>
              </div>
            </div>
          ))}
        </div>

        {/* Footer */}
        {prompts.length > 0 && (
          <div style={{ padding: '8px 16px', borderTop: '1px solid var(--z800)', fontSize: 11, color: 'var(--z700)', flexShrink: 0 }}>
            {filtered.length} de {prompts.length} prompts • clique para reenviar
          </div>
        )}
      </div>
    </div>
  )
}
