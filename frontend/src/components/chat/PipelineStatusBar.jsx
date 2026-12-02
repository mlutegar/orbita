import React, { useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'
import Icon from '../Icon'

const STAGES = [
  { key: 'criando_plano', label: 'Criar Plano',          icon: <Icon name="copy" />, bg: 'var(--blue-dim)', color: 'var(--t-blue2)', border: '#3b82f6' },
  { key: 'implementando', label: 'Implementar',           icon: <Icon name="settings" />, bg: 'var(--amber-dim)', color: 'var(--t-orange)', border: '#ea580c' },
  { key: 'testando',      label: 'Testar',                icon: <Icon name="flask" />, bg: 'var(--card2)', color: 'var(--t-purple)', border: '#7c3aed' },
  { key: 'sugerindo',     label: 'Sugerir Melhorias',     icon: <Icon name="idea" />, bg: 'var(--amber-dim)', color: 'var(--t-amber2)', border: '#d97706' },
  { key: 'melhorias',     label: 'Impl. Melhorias',       icon: <Icon name="done" />, bg: 'var(--purple-dim)', color: 'var(--t-purple2)', border: '#7c3aed' },
  { key: 'finalizado',    label: 'Finalizar',             icon: <Icon name="party" />, bg: 'var(--green-dim)', color: 'var(--t-green2)', border: '#16a34a' },
]

export default function PipelineStatusBar({ onAdvance, onAdvanceRequest, onExit }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const tab = activeKey ? tabs[activeKey] : null
  const pipeline = tab?.pipeline
  const [editingStage, setEditingStage] = useState(false)

  // Inativo: sem barra no topo do chat (P38). Ativar fica no menu ⋯ da aba.
  if (!pipeline?.active) return null

  // ── Ativo ───────────────────────────────────────────────────────────────────
  const currentIdx = STAGES.findIndex(s => s.key === pipeline.stage)
  const current = STAGES[currentIdx] || { label: pipeline.stage, icon: <Icon name="play" />, bg: 'var(--z900)', color: '#fff', border: '#444' }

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
          <span style={{ fontSize: '13px', opacity: 0.6 }}><Icon name="factory" /></span>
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
          ><Icon name="edit" /></button>
        </div>

        {/* Botão "Implementar →" — só em criando_plano aguardando */}
        {pipeline.stage === 'criando_plano' && !tab?.busy && (
          <button
            onClick={onAdvanceRequest || onAdvance}
            style={{
              fontSize: '11px', fontWeight: 700,
              padding: '5px 11px', borderRadius: '7px',
              background: 'var(--green-dim)', color: 'var(--t-green)',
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
            color: 'rgba(var(--ov), 0.35)',
            border: '1px solid rgba(var(--ov), 0.1)',
            fontWeight: 600,
            whiteSpace: 'nowrap',
          }}
        ><Icon name="x" /></button>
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
                  ? 'rgba(var(--ov), 0.3)'
                  : 'rgba(var(--ov), 0.08)',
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
                  background: isCurrent ? s.bg : 'rgba(var(--ov), 0.04)',
                  color: isCurrent ? s.color : 'rgba(var(--ov), 0.45)',
                  border: `1px solid ${isCurrent ? s.border : 'rgba(var(--ov), 0.1)'}`,
                  cursor: 'pointer', fontWeight: isCurrent ? 700 : 500,
                  transition: 'all 0.12s',
                }}
              >
                {s.icon} {s.label}{isCurrent ? <>{" "}<Icon name="check" /></> : ''}
              </button>
            )
          })}
          <button
            onClick={() => setEditingStage(false)}
            style={{
              padding: '4px 8px', borderRadius: '7px', fontSize: '11px',
              background: 'none', color: 'rgba(var(--ov), 0.3)',
              border: '1px solid rgba(var(--ov), 0.08)', cursor: 'pointer',
            }}
          ><Icon name="x" /></button>
        </div>
      )}
    </div>
  )
}
