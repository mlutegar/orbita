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
      background: 'var(--card)',
      borderTop: '2px solid rgba(255,255,255,0.1)',
      padding: '14px 16px',
      display: 'flex',
      flexDirection: 'column',
      gap: '10px',
      flexShrink: 0,
    }}>
      {!showFeedback ? (
        <>
          {/* Cabeçalho */}
          <div>
            <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--fg)', marginBottom: '2px' }}>
              Testou no app?
            </div>
            <div style={{ fontSize: '12px', color: 'var(--muted)', lineHeight: 1.5 }}>
              Sua resposta define a próxima etapa da linha de produção.
            </div>
          </div>

          {/* Botões de decisão */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
            <button
              onClick={onSuccess}
              style={{
                padding: '9px 18px', borderRadius: '8px',
                background: 'rgba(255,255,255,0.9)', color: '#111',
                border: 'none', cursor: 'pointer',
                fontWeight: 600, fontSize: '13px',
                transition: 'background 0.12s',
              }}
            >
              Funcionou
            </button>
            <button
              onClick={() => setShowFeedback(true)}
              style={{
                padding: '9px 18px', borderRadius: '8px',
                background: 'transparent', color: 'rgba(255,255,255,0.75)',
                border: '1px solid rgba(255,255,255,0.15)', cursor: 'pointer',
                fontWeight: 500, fontSize: '13px',
                transition: 'border-color 0.12s',
              }}
            >
              Não funcionou
            </button>
            <button
              onClick={handleAskHowToTest}
              style={{
                padding: '9px 12px', borderRadius: '8px',
                background: 'transparent', color: 'var(--muted)',
                border: 'none', cursor: 'pointer',
                fontSize: '13px',
              }}
            >
              Não sei como testar
            </button>
          </div>
        </>
      ) : (
        <>
          {/* Feedback de falha */}
          <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--fg)' }}>
            Descreva o problema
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
              background: 'var(--input)', color: 'var(--fg)',
              border: '1px solid rgba(255,255,255,0.12)',
              fontSize: '13px', lineHeight: 1.5,
              boxSizing: 'border-box',
              outline: 'none',
            }}
          />
          <div style={{ display: 'flex', gap: '8px' }}>
            <button
              onClick={() => { setShowFeedback(false); setFeedback('') }}
              style={{
                padding: '9px 16px', borderRadius: '8px',
                background: 'transparent', color: 'var(--muted)',
                border: '1px solid rgba(255,255,255,0.1)', cursor: 'pointer',
                fontSize: '13px',
              }}
            >
              Voltar
            </button>
            <button
              onClick={handleFailure}
              disabled={!feedback.trim()}
              style={{
                flex: 1, padding: '9px 0', borderRadius: '8px',
                background: feedback.trim() ? 'rgba(255,255,255,0.9)' : 'rgba(255,255,255,0.05)',
                color: feedback.trim() ? '#111' : 'rgba(255,255,255,0.3)',
                border: 'none',
                cursor: feedback.trim() ? 'pointer' : 'not-allowed',
                fontWeight: 600, fontSize: '13px',
                transition: 'background 0.12s',
              }}
            >
              Tentar novamente com mais info
            </button>
          </div>
        </>
      )}
    </div>
  )
}
