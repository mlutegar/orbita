import React, { useState, useMemo, useRef, useEffect } from 'react'
import Icon from '../Icon'

// Destaca o termo buscado no texto (mesma lógica do PromptHistoryScreen)
function highlight(text, term) {
  if (!term || !text) return text
  const parts = text.split(new RegExp(`(${term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi'))
  return parts.map((p, i) =>
    p.toLowerCase() === term
      ? <mark key={i} style={{ background: '#ffd166', color: '#000', borderRadius: '3px', padding: '0 2px' }}>{p}</mark>
      : p
  )
}

/**
 * Painel sobreposto que lista os prompts enviados pelo usuário NA CONVERSA ATUAL.
 * - `prompts`: array de { pos, text } onde `pos` é o índice usado por jumpToUserMsg.
 * - `onJump(pos)`: pula até a mensagem no log.
 * - `onClose()`: fecha o painel.
 */
export default function PromptJumpPanel({ prompts, onJump, onClose }) {
  const [search, setSearch] = useState('')
  const inputRef = useRef(null)

  useEffect(() => {
    setTimeout(() => inputRef.current?.focus(), 50)
  }, [])

  const term = search.trim().toLowerCase()
  const shown = useMemo(
    () => prompts.filter(p => !term || (p.text || '').toLowerCase().includes(term)),
    [prompts, term]
  )

  function jump(pos) {
    onJump(pos)
    onClose()
  }

  return (
    <div className="menu-overlay" onClick={onClose}>
      <div
        className="menu-sheet"
        onClick={e => e.stopPropagation()}
        style={{ maxHeight: '80vh', display: 'flex', flexDirection: 'column' }}
      >
        <div className="menu-handle" />
        <div className="menu-section-title" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <span><Icon name="note" /> Meus prompts nesta conversa</span>
        </div>

        <input
          ref={inputRef}
          className="txt"
          placeholder="filtrar prompts..."
          value={search}
          onChange={e => setSearch(e.target.value)}
          style={{ margin: '4px 12px 8px' }}
        />

        <div style={{ padding: '0 16px 6px', fontSize: '12px', color: 'var(--muted)' }}>
          {term
            ? `${shown.length} resultado${shown.length !== 1 ? 's' : ''} de ${prompts.length}`
            : `${prompts.length} prompt${prompts.length !== 1 ? 's' : ''} enviados`}
        </div>

        <div style={{ overflow: 'auto', flex: 1, paddingBottom: '8px' }}>
          {shown.length === 0 && (
            <div style={{ color: 'var(--muted)', fontSize: '14px', padding: '10px 16px' }}>
              {prompts.length === 0 ? 'Você ainda não enviou mensagens nesta conversa.' : 'Nenhum prompt corresponde ao filtro.'}
            </div>
          )}
          {shown.map((p) => (
            <button
              key={p.pos}
              className="menu-item"
              onClick={() => jump(p.pos)}
              style={{
                display: 'flex', alignItems: 'flex-start', gap: '8px',
                textAlign: 'left', width: '100%', lineHeight: 1.35,
              }}
            >
              <span style={{ color: 'var(--muted)', fontSize: '12px', flexShrink: 0, marginTop: '1px' }}>
                #{p.pos + 1}
              </span>
              <span style={{
                fontSize: '14px', whiteSpace: 'pre-wrap', wordBreak: 'break-word',
                display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden',
              }}>
                {highlight(p.text, term)}
              </span>
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}
