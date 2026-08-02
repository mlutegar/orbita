import React, { useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'

const STAGES = [
  { key: 'criando_plano', label: 'Criar Plano',          icon: '📋', bg: '#1e3a5f', color: '#93c5fd', border: '#3b82f6' },
  { key: 'implementando', label: 'Implementar',           icon: '⚙️', bg: '#431407', color: '#fdba74', border: '#ea580c' },
  { key: 'testando',      label: 'Testar',                icon: '🧪', bg: '#1a1a2e', color: '#c084fc', border: '#7c3aed' },
  { key: 'sugerindo',     label: 'Sugerir Melhorias',     icon: '💡', bg: '#422006', color: '#fde68a', border: '#d97706' },
  { key: 'melhorias',     label: 'Impl. Melhorias',       icon: '✅', bg: '#2e1065', color: '#d8b4fe', border: '#7c3aed' },
  { key: 'finalizado',    label: 'Finalizar',             icon: '🎉', bg: '#052e16', color: '#86efac', border: '#16a34a' },
]

export default function PipelineStatusBar({ onAdvance, onAdvanceRequest, onExit, onActivate }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const tab = activeKey ? tabs[activeKey] : null
  const pipeline = tab?.pipeline
  const [editingStage, setEditingStage] = useState(false)

  // ── Inativo: botão para ativar ──────────────────────────────────────────────
  if (!pipeline?.active) {
    if (!onActivate) return null
    return (
      <button
        onClick={onActivate}
        style={{
          width: '100%', padding: '7px 14px',
          background: 'rgba(30,58,95,0.25)', color: '#93c5fd',
          border: 'none', borderBottom: '1px solid rgba(59,130,246,0.12)',
          cursor: 'pointer', fontSize: '12px', fontWeight: 600,
          textAlign: 'left', display: 'flex', alignItems: 'center', gap: '8px',
          flexShrink: 0,
        }}
      >
        <span style={{ fontSize: '14px' }}>🏭</span>
        <span style={{ flex: 1 }}>Ativar Linha de Produção</span>
        <span style={{ opacity: 0.4, fontSize: '14px' }}>+</span>
      </button>
    )
  }

  // ── Ativo ───────────────────────────────────────────────────────────────────
  const currentIdx = STAGES.findIndex(s => s.key === pipeline.stage)
  const current = STAGES[currentIdx] || { label: pipeline.stage, icon: '▶', bg: '#1a1a1a', color: '#fff', border: '#444' }

  function overrideStage(newStage) {
    if (!activeKey) return
    dispatch({ type: 'PIPELINE_SET_STAGE', key: activeKey, stage: newStage })
    api('/api/pipeline', { key: activeKey, pipeline: { ...pipeline, stage: newStage, awaitingAdvance: false } }).catch(() => {})
    setEditingStage(false)
  }

  return (
    <div style={{
      background: 'var(--card)',
      borderBottom: `2px solid ${current.border}`,
      padding: '8px 14px',
      display: 'flex', flexDirection: 'column', gap: '7px',
      flexShrink: 0,
    }}>
      {/* ── Linha superior ── */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
        {/* Título */}
        <div style={{ flex: 1, display: 'flex', alignItems: 'center', gap: '6px' }}>
          <span style={{ fontSize: '13px', opacity: 0.6 }}>🏭</span>
          <span style={{ fontSize: '12px', fontWeight: 700, color: 'var(--fg)', letterSpacing: '-0.01em' }}>
            Linha de Produção
          </span>
          <span style={{ fontSize: '11px', color: 'var(--muted)', opacity: 0.7 }}>
            · Etapa {currentIdx + 1} de {STAGES.length}
          </span>
          {/* Botão editar estágio */}
          <button
            onClick={() => setEditingStage(v => !v)}
            title="Alterar estágio"
            style={{
              background: 'none', border: 'none', cursor: 'pointer',
              fontSize: '11px', opacity: editingStage ? 0.8 : 0.3,
              padding: '0 2px', lineHeight: 1,
              transition: 'opacity 0.15s',
            }}
          >✏️</button>
        </div>

        {/* Botão "Implementar →" — só em criando_plano aguardando */}
        {pipeline.awaitingAdvance && pipeline.stage === 'criando_plano' && (
          <button
            onClick={onAdvanceRequest || onAdvance}
            style={{
              fontSize: '11px', fontWeight: 700,
              padding: '5px 11px', borderRadius: '7px',
              background: '#14532d', color: '#4ade80',
              border: '1px solid #16a34a', cursor: 'pointer',
              whiteSpace: 'nowrap',
            }}
          >
            Implementar →
          </button>
        )}

        {/* Botão cancelar */}
        <button
          onClick={onExit}
          title="Cancelar Linha de Produção"
          style={{
            fontSize: '11px', padding: '5px 10px',
            borderRadius: '7px', cursor: 'pointer',
            background: 'transparent',
            color: 'rgba(255,255,255,0.35)',
            border: '1px solid rgba(255,255,255,0.1)',
            fontWeight: 600,
            whiteSpace: 'nowrap',
          }}
        >✕</button>
      </div>

      {/* ── Stepper horizontal (estilo border-top) ── */}
      <div style={{ display: 'flex', gap: '3px' }}>
        {STAGES.map((s, i) => {
          const done = i < currentIdx
          const active = i === currentIdx
          return (
            <div key={s.key} style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: '3px' }}>
              <div style={{
                height: '2px',
                borderRadius: '2px',
                background: active
                  ? current.color
                  : done
                  ? 'rgba(255,255,255,0.3)'
                  : 'rgba(255,255,255,0.08)',
                transition: 'background 0.3s',
              }} />
              {active && (
                <div style={{
                  fontSize: '9px', color: current.color,
                  fontWeight: 700, opacity: 0.9, whiteSpace: 'nowrap',
                  letterSpacing: '0.01em',
                }}>
                  {s.label}
                </div>
              )}
            </div>
          )
        })}
      </div>

      {/* ── Seletor de estágio ── */}
      {editingStage && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '5px', paddingTop: '2px' }}>
          {STAGES.map(s => {
            const isCurrent = pipeline.stage === s.key
            return (
              <button
                key={s.key}
                onClick={() => isCurrent ? setEditingStage(false) : overrideStage(s.key)}
                style={{
                  padding: '4px 10px', borderRadius: '7px', fontSize: '11px',
                  background: isCurrent ? s.bg : 'rgba(255,255,255,0.04)',
                  color: isCurrent ? s.color : 'rgba(255,255,255,0.45)',
                  border: `1px solid ${isCurrent ? s.border : 'rgba(255,255,255,0.1)'}`,
                  cursor: 'pointer', fontWeight: isCurrent ? 700 : 500,
                  transition: 'all 0.12s',
                }}
              >
                {s.icon} {s.label}{isCurrent ? ' ✓' : ''}
              </button>
            )
          })}
          <button
            onClick={() => setEditingStage(false)}
            style={{
              padding: '4px 8px', borderRadius: '7px', fontSize: '11px',
              background: 'none', color: 'rgba(255,255,255,0.3)',
              border: '1px solid rgba(255,255,255,0.08)', cursor: 'pointer',
            }}
          >✕</button>
        </div>
      )}
    </div>
  )
}
