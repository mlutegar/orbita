import React, { useState } from 'react'
import { useApp } from '../../context/AppContext'
import Icon from '../Icon'

function wordCount(str) {
  return str ? str.trim().split(/\s+/).filter(Boolean).length : 0
}

export default function SuggestionsPanel({ onImplement, onNextRound, onFinalize, onRetry }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const tab = activeKey ? tabs[activeKey] : null
  const pipeline = tab?.pipeline

  const [expandedIds, setExpandedIds] = useState(new Set())

  if (pipeline?.stage !== 'melhorias') return null

  const { suggestions = [], awaitingAdvance } = pipeline
  const selected = suggestions.filter(s => s.selected)

  const totalWords = selected.reduce((acc, s) => acc + wordCount(s.title) + wordCount(s.description), 0)

  function toggleSuggestion(id) {
    dispatch({ type: 'PIPELINE_TOGGLE_SUGGESTION', key: activeKey, id })
  }

  function toggleExpand(id) {
    setExpandedIds(prev => {
      const next = new Set(prev)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })
  }

  function reorder(id, direction) {
    dispatch({ type: 'PIPELINE_REORDER_SUGGESTION', key: activeKey, id, direction })
  }

  const btnBase = {
    background: 'none', border: 'none', cursor: 'pointer',
    padding: '2px 4px', borderRadius: '4px', lineHeight: 1,
    color: 'var(--muted)', fontSize: '12px',
  }

  return (
    <div style={{
      borderTop: '1px solid #7c3aed',
      background: 'var(--purple-dim)',
      maxHeight: '320px',
      overflowY: 'auto',
      flexShrink: 0,
    }}>
      {!awaitingAdvance ? (
        <>
          <div style={{
            padding: '8px 12px 4px',
            fontSize: '11px', fontWeight: 700,
            color: 'var(--t-violet)', textTransform: 'uppercase', letterSpacing: '0.05em',
          }}>
            Selecione as melhorias a implementar:
          </div>

          {suggestions.length === 0 ? (
            <div style={{ padding: '12px', fontSize: '13px', color: 'var(--muted)', textAlign: 'center' }}>
              Nenhuma sugestão encontrada na resposta.<br />
              {onRetry && (
                <button
                  onClick={onRetry}
                  style={{
                    marginTop: '8px', padding: '7px 16px',
                    borderRadius: '8px', border: '1px solid #7c3aed',
                    background: 'rgba(124,58,237,0.15)', color: 'var(--t-violet)',
                    fontSize: '12px', fontWeight: 600, cursor: 'pointer',
                  }}
                >
                  <Icon name="refresh" /> Tentar novamente
                </button>
              )}
            </div>
          ) : (
            suggestions.map((s, idx) => {
              const isExpanded = expandedIds.has(s.id)
              const hasDesc = !!s.description
              return (
                <div
                  key={s.id}
                  style={{
                    display: 'flex', alignItems: 'flex-start',
                    background: s.selected ? 'rgba(124,58,237,0.15)' : 'transparent',
                    borderLeft: s.selected ? '3px solid #7c3aed' : '3px solid transparent',
                    borderBottom: '1px solid rgba(var(--ov), 0.05)',
                  }}
                >
                  {/* Checkbox + conteúdo */}
                  <button
                    onClick={() => toggleSuggestion(s.id)}
                    style={{
                      flex: 1, textAlign: 'left',
                      padding: '8px 8px 8px 12px',
                      background: 'none', border: 'none',
                      color: s.selected ? '#d8b4fe' : 'var(--muted)',
                      fontSize: '13px', lineHeight: 1.4, cursor: 'pointer',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'flex-start', gap: '8px' }}>
                      <span style={{ fontSize: '14px', flexShrink: 0, marginTop: '1px' }}>
                        {s.selected ? <Icon name="checked" /> : <Icon name="unchecked" />}
                      </span>
                      <div style={{ flex: 1 }}>
                        <div style={{ fontWeight: 600 }}>{s.title}</div>
                        {hasDesc && isExpanded && (
                          <div style={{
                            fontSize: '12px',
                            color: s.selected ? '#a78bfa' : 'var(--muted)',
                            marginTop: '3px',
                            opacity: 0.85,
                            lineHeight: 1.5,
                          }}>
                            {s.description}
                          </div>
                        )}
                      </div>
                    </div>
                  </button>

                  {/* Controles: expandir + reordenar */}
                  <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', paddingTop: '6px', paddingRight: '6px', gap: '1px' }}>
                    {hasDesc && (
                      <button onClick={() => toggleExpand(s.id)} style={{ ...btnBase, color: isExpanded ? '#a78bfa' : 'var(--muted)' }} title={isExpanded ? 'Ocultar descrição' : 'Ver descrição'}>
                        {isExpanded ? <Icon name="chevron-up" /> : <Icon name="chevron-down" />}
                      </button>
                    )}
                    <button onClick={() => reorder(s.id, 'up')} disabled={idx === 0} style={{ ...btnBase, opacity: idx === 0 ? 0.3 : 1 }} title="Mover para cima"><Icon name="arrow-up" /></button>
                    <button onClick={() => reorder(s.id, 'down')} disabled={idx === suggestions.length - 1} style={{ ...btnBase, opacity: idx === suggestions.length - 1 ? 0.3 : 1 }} title="Mover para baixo"><Icon name="arrow-down" /></button>
                  </div>
                </div>
              )
            })
          )}

          <div style={{ display: 'flex', gap: '8px', padding: '8px 12px', alignItems: 'center' }}>
            <button
              onClick={onImplement}
              disabled={selected.length === 0}
              style={{
                flex: 1, padding: '10px',
                borderRadius: '10px', border: 'none', cursor: selected.length ? 'pointer' : 'not-allowed',
                background: selected.length ? 'var(--purple-dim)' : 'var(--card2)',
                color: selected.length ? '#c084fc' : 'var(--muted)',
                fontWeight: 700, fontSize: '13px',
                outline: selected.length ? '1px solid #7c3aed' : 'none',
              }}
            >
              {selected.length > 0
                ? `Implementar ${selected.length} • ~${totalWords} palavras`
                : 'Implementar selecionadas'}
            </button>
            <button
              onClick={onFinalize}
              style={{
                padding: '10px 14px',
                borderRadius: '10px', border: '1px solid var(--border)', cursor: 'pointer',
                background: 'var(--card2)', color: 'var(--muted)', fontSize: '13px',
              }}
            >
              Pular
            </button>
          </div>
        </>
      ) : (
        <div style={{ padding: '12px', display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          <span style={{ flex: 1, fontSize: '13px', color: 'var(--t-green2)', fontWeight: 600 }}>
            <Icon name="check" /> Melhorias implementadas!
          </span>
          <button
            onClick={onNextRound}
            style={{
              padding: '8px 14px', borderRadius: '10px', cursor: 'pointer',
              background: 'var(--amber-dim)', color: 'var(--t-amber2)',
              border: '1px solid #d97706', fontSize: '13px', fontWeight: 600,
            }}
          >
            Mais melhorias?
          </button>
          <button
            onClick={onFinalize}
            style={{
              padding: '8px 14px', borderRadius: '10px', cursor: 'pointer',
              background: 'var(--green-dim)', color: 'var(--t-green)',
              border: '1px solid #16a34a', fontSize: '13px', fontWeight: 700,
            }}
          >
            Finalizar <Icon name="check" />
          </button>
        </div>
      )}
    </div>
  )
}
