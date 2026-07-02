import React from 'react'
import { useApp } from '../../context/AppContext'

const STAGES = {
  criando_plano: { label: '📋 Criando Plano',          bg: '#1e3a5f', color: '#93c5fd', border: '#3b82f6' },
  implementando: { label: '⚙️ Implementando',           bg: '#431407', color: '#fdba74', border: '#ea580c' },
  sugerindo:     { label: '💡 Sugerindo Melhorias',     bg: '#422006', color: '#fde68a', border: '#d97706' },
  melhorias:     { label: '✅ Implementando Melhorias', bg: '#2e1065', color: '#d8b4fe', border: '#7c3aed' },
  finalizado:    { label: '🎉 Finalizado',              bg: '#052e16', color: '#86efac', border: '#16a34a' },
}

export default function PipelineStatusBar({ onAdvance, onExit }) {
  const { state } = useApp()
  const { activeKey, tabs } = state
  const tab = activeKey ? tabs[activeKey] : null
  const pipeline = tab?.pipeline

  if (!pipeline?.active) return null

  const info = STAGES[pipeline.stage] || { label: pipeline.stage, bg: '#1a1a1a', color: '#fff', border: '#444' }

  return (
    <div style={{
      background: info.bg,
      borderBottom: `1px solid ${info.border}`,
      padding: '6px 12px',
      display: 'flex', alignItems: 'center', gap: '8px',
      flexShrink: 0,
    }}>
      {/* Indicador de estágio */}
      <span style={{ fontSize: '12px', fontWeight: 700, color: info.color, flex: 1 }}>
        {info.label}
      </span>

      {/* Progresso visual */}
      <div style={{ display: 'flex', gap: '3px', alignItems: 'center' }}>
        {Object.keys(STAGES).map(s => (
          <div
            key={s}
            style={{
              width: s === pipeline.stage ? '20px' : '6px',
              height: '6px',
              borderRadius: '3px',
              background: s === pipeline.stage ? info.color : (
                Object.keys(STAGES).indexOf(s) < Object.keys(STAGES).indexOf(pipeline.stage)
                  ? 'rgba(255,255,255,0.3)'
                  : 'rgba(255,255,255,0.1)'
              ),
              transition: 'width 0.2s',
            }}
          />
        ))}
      </div>

      {/* Botão "Próxima Etapa" — só aparece em criando_plano quando Claude terminou */}
      {pipeline.awaitingAdvance && pipeline.stage === 'criando_plano' && (
        <button
          onClick={onAdvance}
          style={{
            fontSize: '12px', fontWeight: 700,
            padding: '4px 10px', borderRadius: '8px',
            background: '#14532d', color: '#4ade80',
            border: '1px solid #16a34a', cursor: 'pointer',
            whiteSpace: 'nowrap',
          }}
        >
          Próxima Etapa →
        </button>
      )}

      {/* Botão sair do pipeline */}
      <button
        onClick={onExit}
        title="Sair do modo Linha de Produção"
        style={{
          fontSize: '12px', padding: '2px 6px',
          borderRadius: '6px', cursor: 'pointer',
          background: 'rgba(255,255,255,0.08)',
          color: 'rgba(255,255,255,0.5)',
          border: '1px solid rgba(255,255,255,0.1)',
        }}
      >✕</button>
    </div>
  )
}
