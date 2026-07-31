import React from 'react'
import { useApp } from '../../context/AppContext'

const STAGES = [
  { key: 'criando_plano', label: 'Criar Plano',          icon: '📋', bg: '#1e3a5f', color: '#93c5fd', border: '#3b82f6' },
  { key: 'implementando', label: 'Implementar',           icon: '⚙️', bg: '#431407', color: '#fdba74', border: '#ea580c' },
  { key: 'testando',      label: 'Testar',                icon: '🧪', bg: '#1a1a2e', color: '#c084fc', border: '#7c3aed' },
  { key: 'sugerindo',     label: 'Sugerir Melhorias',     icon: '💡', bg: '#422006', color: '#fde68a', border: '#d97706' },
  { key: 'melhorias',     label: 'Impl. Melhorias',       icon: '✅', bg: '#2e1065', color: '#d8b4fe', border: '#7c3aed' },
  { key: 'finalizado',    label: 'Finalizar',             icon: '🎉', bg: '#052e16', color: '#86efac', border: '#16a34a' },
]

export default function PipelineStatusBar({ onAdvance, onAdvanceRequest, onExit }) {
  const { state } = useApp()
  const { activeKey, tabs } = state
  const tab = activeKey ? tabs[activeKey] : null
  const pipeline = tab?.pipeline

  if (!pipeline?.active) return null

  const currentIdx = STAGES.findIndex(s => s.key === pipeline.stage)
  const current = STAGES[currentIdx] || { label: pipeline.stage, icon: '▶', bg: '#1a1a1a', color: '#fff', border: '#444' }

  return (
    <div style={{
      background: current.bg,
      borderBottom: `2px solid ${current.border}`,
      padding: '10px 14px',
      display: 'flex', flexDirection: 'column', gap: '8px',
      flexShrink: 0,
    }}>
      {/* Linha superior: ícone + título + etapa X/N + botão cancelar */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
        <span style={{ fontSize: '18px' }}>{current.icon}</span>
        <div style={{ flex: 1 }}>
          <div style={{ fontSize: '13px', fontWeight: 800, color: current.color, lineHeight: 1.2 }}>
            🏭 Linha de Produção
          </div>
          <div style={{ fontSize: '11px', color: current.color, opacity: 0.75, marginTop: '1px' }}>
            Etapa {currentIdx + 1} de {STAGES.length} — {current.label}
          </div>
        </div>

        {/* Botão "Implementar →" — só em criando_plano aguardando */}
        {pipeline.awaitingAdvance && pipeline.stage === 'criando_plano' && (
          <button
            onClick={onAdvanceRequest || onAdvance}
            style={{
              fontSize: '12px', fontWeight: 700,
              padding: '6px 12px', borderRadius: '8px',
              background: '#14532d', color: '#4ade80',
              border: '1px solid #16a34a', cursor: 'pointer',
              whiteSpace: 'nowrap',
            }}
          >
            Implementar →
          </button>
        )}

        {/* Botão cancelar pipeline */}
        <button
          onClick={onExit}
          title="Cancelar Linha de Produção"
          style={{
            fontSize: '12px', padding: '6px 10px',
            borderRadius: '8px', cursor: 'pointer',
            background: 'rgba(255,255,255,0.08)',
            color: 'rgba(255,255,255,0.6)',
            border: '1px solid rgba(255,255,255,0.15)',
            fontWeight: 600,
            whiteSpace: 'nowrap',
          }}
        >✕ Cancelar</button>
      </div>

      {/* Barra de progresso por etapas */}
      <div style={{ display: 'flex', gap: '4px', alignItems: 'center' }}>
        {STAGES.map((s, i) => {
          const done = i < currentIdx
          const active = i === currentIdx
          return (
            <div key={s.key} style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: '2px', alignItems: 'center' }}>
              <div style={{
                height: active ? '5px' : '3px',
                borderRadius: '3px',
                width: '100%',
                background: active
                  ? current.color
                  : done
                  ? 'rgba(255,255,255,0.35)'
                  : 'rgba(255,255,255,0.1)',
                transition: 'all 0.3s',
              }} />
              {active && (
                <div style={{ fontSize: '9px', color: current.color, fontWeight: 700, opacity: 0.9, whiteSpace: 'nowrap' }}>
                  {s.label}
                </div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
