import React from 'react'
import { useApp } from '../../context/AppContext'

export default function SuggestionsPanel({ onImplement, onNextRound, onFinalize }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const tab = activeKey ? tabs[activeKey] : null
  const pipeline = tab?.pipeline

  if (pipeline?.stage !== 'melhorias') return null

  const { suggestions = [], awaitingAdvance } = pipeline
  const selected = suggestions.filter(s => s.selected)

  function toggleSuggestion(id) {
    dispatch({ type: 'PIPELINE_TOGGLE_SUGGESTION', key: activeKey, id })
  }

  return (
    <div style={{
      borderTop: '1px solid #7c3aed',
      background: '#1a0f2e',
      maxHeight: '280px',
      overflowY: 'auto',
      flexShrink: 0,
    }}>
      {!awaitingAdvance ? (
        <>
          <div style={{
            padding: '8px 12px 4px',
            fontSize: '11px', fontWeight: 700,
            color: '#a78bfa', textTransform: 'uppercase', letterSpacing: '0.05em',
          }}>
            Selecione as melhorias a implementar:
          </div>

          {suggestions.length === 0 ? (
            <div style={{ padding: '12px', fontSize: '13px', color: 'var(--muted)', textAlign: 'center' }}>
              Nenhuma sugestão encontrada na resposta.<br />
              <span style={{ fontSize: '12px' }}>Tente pedir sugestões manualmente.</span>
            </div>
          ) : (
            suggestions.map(s => (
              <button
                key={s.id}
                onClick={() => toggleSuggestion(s.id)}
                style={{
                  display: 'block', width: '100%', textAlign: 'left',
                  padding: '8px 12px',
                  background: s.selected ? 'rgba(124,58,237,0.15)' : 'transparent',
                  borderLeft: s.selected ? '3px solid #7c3aed' : '3px solid transparent',
                  borderTop: 'none', borderRight: 'none', borderBottom: '1px solid rgba(255,255,255,0.05)',
                  color: s.selected ? '#d8b4fe' : 'var(--muted)',
                  fontSize: '13px', lineHeight: 1.4, cursor: 'pointer',
                }}
              >
                <span style={{ marginRight: '8px', fontSize: '14px' }}>
                  {s.selected ? '☑' : '☐'}
                </span>
                {s.text}
              </button>
            ))
          )}

          <div style={{ display: 'flex', gap: '8px', padding: '8px 12px' }}>
            <button
              onClick={onImplement}
              disabled={selected.length === 0}
              style={{
                flex: 1, padding: '10px',
                borderRadius: '10px', border: 'none', cursor: selected.length ? 'pointer' : 'not-allowed',
                background: selected.length ? '#2e1065' : 'var(--card2)',
                color: selected.length ? '#c084fc' : 'var(--muted)',
                fontWeight: 700, fontSize: '13px',
                outline: selected.length ? '1px solid #7c3aed' : 'none',
              }}
            >
              Implementar {selected.length > 0 ? `${selected.length} selecionada${selected.length > 1 ? 's' : ''}` : 'selecionadas'}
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
          <span style={{ flex: 1, fontSize: '13px', color: '#86efac', fontWeight: 600 }}>
            ✓ Melhorias implementadas!
          </span>
          <button
            onClick={onNextRound}
            style={{
              padding: '8px 14px', borderRadius: '10px', cursor: 'pointer',
              background: '#422006', color: '#fde68a',
              border: '1px solid #d97706', fontSize: '13px', fontWeight: 600,
            }}
          >
            Mais melhorias?
          </button>
          <button
            onClick={onFinalize}
            style={{
              padding: '8px 14px', borderRadius: '10px', cursor: 'pointer',
              background: '#052e16', color: '#4ade80',
              border: '1px solid #16a34a', fontSize: '13px', fontWeight: 700,
            }}
          >
            Finalizar ✓
          </button>
        </div>
      )}
    </div>
  )
}
