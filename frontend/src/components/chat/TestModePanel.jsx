import React, { useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'

export default function TestModePanel({ onSuccess, onFailure }) {
  const { state } = useApp()
  const { activeKey, tabs } = state
  const tab = activeKey ? tabs[activeKey] : null
  const pipeline = tab?.pipeline

  const [showFeedback, setShowFeedback] = useState(false)
  const [feedback, setFeedback] = useState('')

  if (!pipeline?.active || pipeline.stage !== 'testando') return null

  function handleAskHowToTest() {
    api('/api/send', { key: activeKey, text: 'Como eu testo essa funcionalidade no frontend?' })
  }

  function handleFailure() {
    if (showFeedback && feedback.trim()) {
      onFailure(feedback.trim())
      setFeedback('')
      setShowFeedback(false)
    } else {
      setShowFeedback(true)
    }
  }

  return (
    <div style={{
      background: '#1a1a2e',
      borderTop: '2px solid #7c3aed',
      padding: '14px 16px',
      display: 'flex',
      flexDirection: 'column',
      gap: '10px',
      flexShrink: 0,
    }}>
      {!showFeedback ? (
        <>
          <div style={{ fontSize: '13px', fontWeight: 700, color: '#c084fc', textAlign: 'center' }}>
            🧪 Teste a implementação no seu app
          </div>
          <div style={{ fontSize: '12px', color: '#a78bfa', textAlign: 'center', opacity: 0.8 }}>
            Verifique se o que foi implementado está funcionando corretamente
          </div>
          <div style={{ display: 'flex', gap: '10px' }}>
            <button
              onClick={onSuccess}
              style={{
                flex: 1, padding: '12px 0', borderRadius: '10px',
                background: '#052e16', color: '#4ade80',
                border: '2px solid #16a34a', cursor: 'pointer',
                fontWeight: 700, fontSize: '14px',
              }}
            >
              ✅ Funcionou!
            </button>
            <button
              onClick={() => setShowFeedback(true)}
              style={{
                flex: 1, padding: '12px 0', borderRadius: '10px',
                background: '#3b0764', color: '#f472b6',
                border: '2px solid #9d174d', cursor: 'pointer',
                fontWeight: 700, fontSize: '14px',
              }}
            >
              ❌ Não funcionou
            </button>
          </div>
          <button
            onClick={handleAskHowToTest}
            style={{
              width: '100%', padding: '10px 0', borderRadius: '10px',
              background: 'rgba(124,58,237,0.12)', color: '#a78bfa',
              border: '1px solid rgba(124,58,237,0.3)', cursor: 'pointer',
              fontWeight: 600, fontSize: '13px',
            }}
          >
            ❓ Não sei como testar
          </button>
        </>
      ) : (
        <>
          <div style={{ fontSize: '13px', fontWeight: 700, color: '#f472b6' }}>
            ❌ O que aconteceu? Descreva o problema:
          </div>
          <textarea
            value={feedback}
            onChange={e => setFeedback(e.target.value)}
            placeholder="Ex: O botão não aparece, dá erro no console, a lista não carrega..."
            autoFocus
            rows={3}
            style={{
              width: '100%', padding: '10px 12px',
              borderRadius: '8px', resize: 'none',
              background: '#0f0f1a', color: '#e2e8f0',
              border: '1px solid #7c3aed',
              fontSize: '13px', lineHeight: 1.5,
              boxSizing: 'border-box',
              outline: 'none',
            }}
          />
          <div style={{ display: 'flex', gap: '8px' }}>
            <button
              onClick={() => { setShowFeedback(false); setFeedback('') }}
              style={{
                padding: '10px 16px', borderRadius: '8px',
                background: 'rgba(255,255,255,0.06)', color: 'rgba(255,255,255,0.5)',
                border: '1px solid rgba(255,255,255,0.12)', cursor: 'pointer',
                fontSize: '13px',
              }}
            >
              Voltar
            </button>
            <button
              onClick={handleFailure}
              disabled={!feedback.trim()}
              style={{
                flex: 1, padding: '10px 0', borderRadius: '8px',
                background: feedback.trim() ? '#3b0764' : 'rgba(255,255,255,0.05)',
                color: feedback.trim() ? '#f472b6' : 'rgba(255,255,255,0.3)',
                border: `1px solid ${feedback.trim() ? '#9d174d' : 'rgba(255,255,255,0.1)'}`,
                cursor: feedback.trim() ? 'pointer' : 'not-allowed',
                fontWeight: 700, fontSize: '13px',
              }}
            >
              ↩ Tentar novamente com mais info
            </button>
          </div>
        </>
      )}
    </div>
  )
}
