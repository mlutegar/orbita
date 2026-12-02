import React, { useState, useEffect, useCallback, useRef } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import Icon from '../Icon'

// ── Prompts padrão da pipeline ────────────────────────────────────────────────
const DEFAULT_PROMPTS = {
  implement:  'Implemente',
  suggest:    'Sugira melhorias para este projeto. Responda SOMENTE com uma lista numerada, sem introdução nem conclusão. Cada item deve ter título em negrito seguido de descrição detalhada:\n1. **Título da melhoria**: Descrição detalhada do que será feito e por quê.',
  retry:      'A implementação anterior não funcionou corretamente.\nTarefa original: {task}\nProblema encontrado: {feedback}\n\nRevise o plano e proponha uma correção.',
  howToTest:  'Como eu testo essa funcionalidade no frontend?',
  finalize:   'Finalizado, dê commit em tudo e dê push',
  nextRound:  'Sugira mais melhorias ou otimizações. Responda SOMENTE com uma lista numerada, sem introdução nem conclusão. Cada item deve ter título em negrito seguido de descrição detalhada:\n1. **Título da melhoria**: Descrição detalhada do que será feito e por quê.',
}

const PROMPT_LABELS = {
  implement:  'Implementar',
  suggest:    'Sugerir melhorias',
  retry:      'Retentar (falhou) — use {task} e {feedback}',
  howToTest:  'Como testar',
  finalize:   'Finalizar',
  nextRound:  'Nova rodada de melhorias',
}

const STAGES = [
  { key: 'criando_plano', label: 'Criar Plano',       icon: <Icon name="copy" />, bg: 'var(--blue-dim)', color: 'var(--t-blue2)', border: '#3b82f6' },
  { key: 'implementando', label: 'Implementar',        icon: <Icon name="settings" />, bg: 'var(--amber-dim)', color: 'var(--t-orange)', border: '#ea580c' },
  { key: 'testando',      label: 'Testar',             icon: <Icon name="flask" />, bg: 'var(--card2)', color: 'var(--t-purple)', border: '#7c3aed' },
  { key: 'sugerindo',     label: 'Sugerir Melhorias',  icon: <Icon name="idea" />, bg: 'var(--amber-dim)', color: 'var(--t-amber2)', border: '#d97706' },
  { key: 'melhorias',     label: 'Impl. Melhorias',    icon: <Icon name="done" />, bg: 'var(--purple-dim)', color: 'var(--t-purple2)', border: '#7c3aed' },
  { key: 'finalizado',    label: 'Finalizar',          icon: <Icon name="party" />, bg: 'var(--green-dim)', color: 'var(--t-green2)', border: '#16a34a' },
]

function useElapsed(startedAt) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 30000)
    return () => clearInterval(id)
  }, [])
  if (!startedAt) return null
  const sec = Math.floor((now - startedAt) / 1000)
  if (sec < 60) return `${sec}s`
  const min = Math.floor(sec / 60)
  if (min < 60) return `${min}min`
  return `${Math.floor(min / 60)}h ${min % 60}min`
}

function LastMessagePreview({ items }) {
  const last = [...(items || [])].reverse().find(it => it.type === 'assistant' && it.text)
  if (!last) return null
  const text = (last.text || '').replace(/\n+/g, ' ').trim()
  if (!text) return null
  return (
    <div style={{
      fontSize: '12px', color: 'var(--muted)',
      lineHeight: 1.5, padding: '8px 10px',
      background: 'rgba(var(--ov), 0.03)',
      borderRadius: '8px',
      borderLeft: '2px solid rgba(var(--ov), 0.1)',
      overflow: 'hidden',
      display: '-webkit-box',
      WebkitLineClamp: 2,
      WebkitBoxOrient: 'vertical',
    }}>
      {text.slice(0, 200)}{text.length > 200 ? '…' : ''}
    </div>
  )
}

// ── Summary bar: chips clicáveis por etapa ────────────────────────────────────
function SummaryBar({ items, filterStage, onFilter }) {
  const stageCounts = STAGES.map(s => ({
    ...s,
    count: items.filter(([, tab]) => tab.pipeline?.stage === s.key).length,
  }))

  return (
    <div style={{
      display: 'flex', gap: '5px', overflowX: 'auto',
      paddingBottom: '2px', flexShrink: 0,
    }}>
      {stageCounts.map(s => {
        const isActive = filterStage === s.key
        return (
          <button
            key={s.key}
            onClick={() => onFilter(isActive ? null : s.key)}
            style={{
              display: 'flex', alignItems: 'center', gap: '4px',
              padding: '4px 9px', borderRadius: '20px', flexShrink: 0,
              background: isActive ? s.bg : 'rgba(var(--ov), 0.04)',
              border: `1px solid ${isActive ? s.border : 'rgba(var(--ov), 0.09)'}`,
              color: isActive ? s.color : 'var(--muted)',
              cursor: 'pointer', fontSize: '11px', fontWeight: 600,
              transition: 'all 0.15s',
              opacity: s.count === 0 ? 0.4 : 1,
            }}
          >
            <span style={{ fontSize: '12px' }}>{s.icon}</span>
            <span>{s.label}</span>
            <span style={{
              background: isActive ? `color-mix(in srgb, ${s.color} 16%, transparent)` : 'rgba(var(--ov), 0.08)',
              color: isActive ? s.color : 'rgba(var(--ov), 0.45)',
              borderRadius: '8px', padding: '0 5px',
              fontSize: '10px', fontWeight: 700, lineHeight: '16px',
            }}>{s.count}</span>
          </button>
        )
      })}
    </div>
  )
}

// ── Row compacto de pipeline ──────────────────────────────────────────────────
function PipelineRow({ tabKey, selected, onToggleSelect, expanded, onToggleExpand }) {
  const { state, dispatch } = useApp()
  const tab = state.tabs[tabKey]
  const pipeline = tab?.pipeline
  const [failFeedback, setFailFeedback] = useState('')
  const [showFailInput, setShowFailInput] = useState(false)
  const [promptText, setPromptText] = useState('')
  const [editingStage, setEditingStage] = useState(false)
  const [expandedSuggIds, setExpandedSuggIds] = useState(new Set())
  const elapsed = useElapsed(pipeline?.startedAt)

  // ── Prompts customizados ──
  const [customPrompts, setCustomPrompts] = useState({})
  const [showPromptEditor, setShowPromptEditor] = useState(false)
  const [draftPrompts, setDraftPrompts] = useState({})
  const saveTimerRef = useRef(null)

  // Carrega prompts do projeto ao expandir
  useEffect(() => {
    if (!expanded || !tab?.path) return
    apiFetch(`/api/project-notes?path=${encodeURIComponent(tab.path)}`)
      .then(r => r.json())
      .then(data => {
        const pp = data.pipeline_prompts || {}
        setCustomPrompts(pp)
        setDraftPrompts(pp)
      })
      .catch(() => {})
  }, [expanded, tab?.path])

  // Resolve prompt: custom ou default
  function p(key) { return customPrompts[key] || DEFAULT_PROMPTS[key] }

  function savePipelinePrompts(prompts) {
    if (!tab?.path) return
    api('/api/project-notes', { path: tab.path, pipeline_prompts: prompts }).catch(() => {})
    setCustomPrompts(prompts)
  }

  function handlePromptChange(key, value) {
    const next = { ...draftPrompts, [key]: value }
    setDraftPrompts(next)
    if (saveTimerRef.current) clearTimeout(saveTimerRef.current)
    saveTimerRef.current = setTimeout(() => savePipelinePrompts(next), 800)
  }

  function resetPrompt(key) {
    const next = { ...draftPrompts }
    delete next[key]
    setDraftPrompts(next)
    savePipelinePrompts(next)
  }

  if (!tab || !pipeline?.active) return null

  const stageIdx = STAGES.findIndex(s => s.key === pipeline.stage)
  const stage = STAGES[stageIdx] || { label: pipeline.stage, icon: <Icon name="play" />, bg: 'var(--z900)', color: '#fff', border: '#444' }
  const isBusy = tab.busy
  const { awaitingAdvance, suggestions = [] } = pipeline
  const selectedSuggestions = suggestions.filter(s => s.selected)

  function goToChat() {
    dispatch({ type: 'SWITCH_TAB', key: tabKey })
    dispatch({ type: 'SET_SCREEN', screen: 'chat' })
  }
  function interrupt() { api('/api/interrupt', { key: tabKey }).catch(() => {}) }
  function advanceToPipeline() {
    dispatch({ type: 'PIPELINE_SET_STAGE', key: tabKey, stage: 'implementando' })
    api('/api/plan', { key: tabKey, on: false })
    api('/api/send', { key: tabKey, text: p('implement') })
  }
  function pipelineTestSuccess() {
    dispatch({ type: 'PIPELINE_SET_STAGE', key: tabKey, stage: 'sugerindo' })
    api('/api/send', { key: tabKey, text: p('suggest') })
  }
  function pipelineTestFailure() {
    if (!failFeedback.trim()) return
    const items = tab?.items || []
    const firstUser = items.find(it => it.type === 'user')
    const originalTask = firstUser?.text || ''
    dispatch({ type: 'PIPELINE_SET_STAGE', key: tabKey, stage: 'criando_plano' })
    dispatch({ type: 'SET_PLAN', key: tabKey, on: true })
    api('/api/plan', { key: tabKey, on: true })
    const retryTemplate = p('retry')
    const enriched = retryTemplate
      .replace('{task}', originalTask)
      .replace('{feedback}', failFeedback.trim())
    api('/api/send', { key: tabKey, text: enriched })
    setFailFeedback(''); setShowFailInput(false)
  }
  function askHowToTest() {
    api('/api/send', { key: tabKey, text: p('howToTest') })
  }
  function pipelineImplementSelected() {
    const selected = (pipeline.suggestions || []).filter(s => s.selected)
    if (!selected.length) return
    const list = selected.map((s, i) => `${i + 1}. ${s.text}`).join('; ')
    dispatch({ type: 'PIPELINE_SET_AWAITING', key: tabKey, value: false })
    api('/api/send', { key: tabKey, text: `Implemente as melhorias: ${list}` })
  }
  function toggleSuggestion(id) { dispatch({ type: 'PIPELINE_TOGGLE_SUGGESTION', key: tabKey, id }) }
  function pipelineRetrySuggestions() {
    dispatch({ type: 'PIPELINE_SET_STAGE', key: tabKey, stage: 'sugerindo' })
    api('/api/send', { key: tabKey, text: p('suggest') })
  }
  function pipelineNextRound() {
    dispatch({ type: 'PIPELINE_SET_STAGE', key: tabKey, stage: 'sugerindo' })
    api('/api/send', { key: tabKey, text: p('nextRound') })
  }
  function pipelineFinalize() {
    dispatch({ type: 'PIPELINE_SET_STAGE', key: tabKey, stage: 'finalizado' })
    api('/api/send', { key: tabKey, text: p('finalize') })
  }
  function exitPipeline() {
    dispatch({ type: 'PIPELINE_EXIT', key: tabKey })
    if (tab?.planOn) {
      dispatch({ type: 'SET_PLAN', key: tabKey, on: false })
      api('/api/plan', { key: tabKey, on: false })
    }
  }
  function sendFreePrompt() {
    if (!promptText.trim()) return
    api('/api/send', { key: tabKey, text: promptText.trim() })
    setPromptText('')
  }
  function overrideStage(newStage) {
    dispatch({ type: 'PIPELINE_SET_STAGE', key: tabKey, stage: newStage })
    api('/api/pipeline', { key: tabKey, pipeline: { ...pipeline, stage: newStage, awaitingAdvance: false } }).catch(() => {})
    setEditingStage(false)
  }

  return (
    <div style={{
      border: `1px solid ${selected ? '#3b82f6' : expanded ? stage.border + '99' : 'rgba(var(--ov), 0.07)'}`,
      borderRadius: '11px',
      background: selected ? 'rgba(59,130,246,0.05)' : 'var(--card)',
      overflow: 'hidden',
      transition: 'border-color 0.15s',
    }}>
      {/* ── Linha compacta ── */}
      <div
        style={{
          display: 'flex', alignItems: 'center', gap: '9px',
          padding: '9px 11px',
          cursor: 'pointer',
          userSelect: 'none',
        }}
        onClick={() => onToggleExpand(tabKey)}
      >
        {/* Checkbox */}
        <div
          onClick={e => { e.stopPropagation(); onToggleSelect(tabKey) }}
          style={{
            width: 17, height: 17, borderRadius: '4px', flexShrink: 0,
            border: `2px solid ${selected ? '#3b82f6' : 'rgba(var(--ov), 0.18)'}`,
            background: selected ? '#3b82f6' : 'transparent',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            cursor: 'pointer', transition: 'all 0.12s',
            fontSize: '10px', color: '#fff', fontWeight: 700,
          }}
        >{selected ? <Icon name="check" /> : ''}</div>

        {/* Stage icon */}
        <span style={{ fontSize: '15px', flexShrink: 0 }}>{stage.icon}</span>

        {/* Name + path */}
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{
            fontSize: '13px', fontWeight: 700, color: 'var(--fg)',
            whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis',
          }}>{tab.name}</div>
          <div style={{
            fontSize: '10px', color: 'var(--muted)', marginTop: '1px',
            whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis',
          }}>{tab.path || ''}</div>
        </div>

        {/* Progress dots */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '3px', flexShrink: 0 }}>
          {STAGES.map((s, i) => {
            const done = i < stageIdx
            const isActive = i === stageIdx
            return (
              <div key={s.key} style={{
                width: isActive ? 9 : 5, height: isActive ? 9 : 5,
                borderRadius: '50%',
                background: isActive ? stage.color : done ? 'rgba(var(--ov), 0.38)' : 'rgba(var(--ov), 0.1)',
                transition: 'all 0.3s', flexShrink: 0,
              }} />
            )
          })}
        </div>

        {/* Stage badge */}
        <span style={{
          fontSize: '10px', padding: '2px 7px', borderRadius: '9px',
          background: stage.bg, color: stage.color,
          border: `1px solid ${stage.border}`,
          fontWeight: 600, whiteSpace: 'nowrap', flexShrink: 0,
        }}>{stage.label}</span>

        {/* Elapsed */}
        {elapsed && (
          <span style={{ fontSize: '10px', color: 'var(--muted)', flexShrink: 0, whiteSpace: 'nowrap' }}>
            {elapsed}
          </span>
        )}

        {/* Busy / perm indicators */}
        {isBusy && <span style={{ fontSize: '11px', flexShrink: 0 }}><Icon name="settings" /></span>}
        {tab.permId && !isBusy && <span style={{ fontSize: '11px', color: 'var(--t-red2)', flexShrink: 0 }}><Icon name="warn" /></span>}

        {/* Quick actions — não propagam o expand */}
        <div style={{ display: 'flex', gap: '4px', flexShrink: 0 }} onClick={e => e.stopPropagation()}>
          {isBusy && (
            <button onClick={interrupt} title="Interromper" style={{
              fontSize: '11px', padding: '3px 8px', borderRadius: '6px',
              background: 'var(--red-dim)', color: 'var(--t-red2)',
              border: '1px solid #ef4444', cursor: 'pointer', fontWeight: 700,
            }}><Icon name="stop-sq" /></button>
          )}

          {/* #1: Ações inline para testando — sem precisar expandir */}
          {pipeline.stage === 'testando' && !isBusy && (
            <>
              <button
                onClick={pipelineTestSuccess}
                title="Funcionou!"
                style={{
                  fontSize: '11px', padding: '3px 9px', borderRadius: '6px',
                  background: 'var(--green-dim)', color: 'var(--t-green)',
                  border: '1px solid #16a34a', cursor: 'pointer', fontWeight: 700,
                }}><Icon name="done" /></button>
              <button
                onClick={() => onToggleExpand(tabKey)}
                title="Não funcionou — expandir para detalhar"
                style={{
                  fontSize: '11px', padding: '3px 9px', borderRadius: '6px',
                  background: 'var(--purple-dim)', color: '#f472b6',
                  border: '1px solid #9d174d', cursor: 'pointer', fontWeight: 700,
                }}><Icon name="error" /></button>
            </>
          )}

          {/* #1: Ação inline para criando_plano quando aguardando */}
          {pipeline.stage === 'criando_plano' && !isBusy && (
            <button
              onClick={advanceToPipeline}
              title="Implementar"
              style={{
                fontSize: '11px', padding: '3px 9px', borderRadius: '6px',
                background: 'var(--green-dim)', color: 'var(--t-green)',
                border: '1px solid #16a34a', cursor: 'pointer', fontWeight: 700,
              }}><Icon name="settings" /> Impl.</button>
          )}

          {/* #1: Ação inline para finalizado */}
          {pipeline.stage === 'finalizado' && (
            <button
              onClick={exitPipeline}
              title="Fechar pipeline"
              style={{
                fontSize: '11px', padding: '3px 9px', borderRadius: '6px',
                background: 'var(--green-dim)', color: 'var(--t-green)',
                border: '1px solid #16a34a', cursor: 'pointer', fontWeight: 600,
              }}>Fechar <Icon name="check" /></button>
          )}

          <button onClick={goToChat} style={{
            fontSize: '11px', padding: '3px 8px', borderRadius: '6px',
            background: 'rgba(var(--ov), 0.06)', color: 'rgba(var(--ov), 0.55)',
            border: '1px solid rgba(var(--ov), 0.1)', cursor: 'pointer',
          }}>Chat →</button>
          <button onClick={exitPipeline} title="Cancelar pipeline" style={{
            fontSize: '11px', padding: '3px 7px', borderRadius: '6px',
            background: 'transparent', color: 'rgba(var(--ov), 0.22)',
            border: '1px solid rgba(var(--ov), 0.07)', cursor: 'pointer',
          }}><Icon name="x" /></button>
        </div>

        {/* Expand chevron */}
        <span style={{ fontSize: '10px', color: 'var(--muted)', opacity: 0.5, flexShrink: 0 }}>
          {expanded ? <Icon name="chevron-up" /> : <Icon name="chevron-down" />}
        </span>
      </div>

      {/* ── Painel expandido ── */}
      {expanded && (
        <div style={{
          borderTop: `1px solid rgba(var(--ov), 0.07)`,
          padding: '12px 14px',
          display: 'flex', flexDirection: 'column', gap: '10px',
          background: 'rgba(0,0,0,0.15)',
        }}>

          {/* Stepper horizontal */}
          <div style={{ display: 'flex', gap: '3px' }}>
            {STAGES.map((s, i) => {
              const done = i < stageIdx
              const isActive = i === stageIdx
              return (
                <div key={s.key} style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: '3px' }}>
                  <div style={{
                    height: '2px', borderRadius: '2px',
                    background: isActive ? stage.color : done ? 'rgba(var(--ov), 0.28)' : 'rgba(var(--ov), 0.08)',
                    transition: 'background 0.3s',
                  }} />
                  {isActive && (
                    <div style={{ fontSize: '9px', color: stage.color, fontWeight: 700, opacity: 0.85, whiteSpace: 'nowrap' }}>
                      {s.label}
                    </div>
                  )}
                </div>
              )
            })}
          </div>

          {/* Etapa info */}
          <div style={{ fontSize: '11px', color: 'var(--muted)', display: 'flex', alignItems: 'center', gap: '5px', flexWrap: 'wrap' }}>
            <span style={{ color: stage.color, fontWeight: 600 }}>Etapa {stageIdx + 1}/{STAGES.length}</span>
            {elapsed && <span style={{ opacity: 0.55 }}>· {elapsed}</span>}
            {pipeline.task && (
              <span style={{ opacity: 0.55 }}>
                · &quot;{pipeline.task.slice(0, 55)}{pipeline.task.length > 55 ? '…' : ''}&quot;
              </span>
            )}
          </div>

          {/* Preview última mensagem */}
          <LastMessagePreview items={tab.items} />

          {/* ── Ações por etapa ── */}

          {/* CRIANDO_PLANO */}
          {pipeline.stage === 'criando_plano' && (
            <>
              {!isBusy ? (
                <div style={{
                  padding: '12px 14px', borderRadius: '10px',
                  background: 'rgba(var(--ov), 0.03)',
                  border: '1px solid rgba(var(--ov), 0.08)',
                }}>
                  <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--fg)', marginBottom: '2px' }}>
                    Plano pronto
                  </div>
                  <div style={{ fontSize: '12px', color: 'var(--muted)', marginBottom: '10px' }}>
                    Revise o plano no chat e inicie a implementação quando estiver pronto.
                  </div>
                  <button onClick={advanceToPipeline} style={{
                    padding: '9px 18px', borderRadius: '8px',
                    background: 'var(--green-dim)', color: 'var(--t-green)',
                    border: '1px solid #16a34a', cursor: 'pointer',
                    fontWeight: 700, fontSize: '13px',
                  }}>Implementar →</button>
                </div>
              ) : (
                <div style={{ display: 'flex', gap: '8px' }}>
                  <input
                    value={promptText}
                    onChange={e => setPromptText(e.target.value)}
                    onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendFreePrompt() } }}
                    placeholder="Enviar mensagem ao Claude…"
                    disabled={isBusy}
                    style={{
                      flex: 1, padding: '10px 12px', borderRadius: '8px',
                      background: 'var(--input)', color: 'var(--fg)',
                      border: '1px solid var(--border)', fontSize: '13px',
                      outline: 'none', opacity: isBusy ? 0.5 : 1,
                    }}
                  />
                  <button onClick={sendFreePrompt} disabled={!promptText.trim() || isBusy} style={{
                    padding: '10px 14px', borderRadius: '8px',
                    background: promptText.trim() && !isBusy ? '#3b82f6' : 'var(--card2)',
                    color: promptText.trim() && !isBusy ? '#fff' : 'var(--muted)',
                    border: 'none', cursor: promptText.trim() && !isBusy ? 'pointer' : 'not-allowed',
                    fontWeight: 700, fontSize: '14px',
                  }}><Icon name="arrow-up" /></button>
                </div>
              )}
            </>
          )}

          {/* IMPLEMENTANDO */}
          {pipeline.stage === 'implementando' && (
            <div style={{
              padding: '10px 14px', borderRadius: '10px',
              background: 'rgba(var(--ov), 0.03)',
              border: '1px solid rgba(var(--ov), 0.07)',
              fontSize: '13px', color: 'var(--muted)',
            }}>
              {isBusy ? 'Implementando…' : 'Aguardando implementação…'}
            </div>
          )}

          {/* TESTANDO: decision bar */}
          {pipeline.stage === 'testando' && !showFailInput && (
            <div style={{
              padding: '12px 14px', borderRadius: '10px',
              background: 'rgba(var(--ov), 0.03)',
              border: '1px solid rgba(var(--ov), 0.08)',
            }}>
              <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--fg)', marginBottom: '2px' }}>
                Testou no app?
              </div>
              <div style={{ fontSize: '12px', color: 'var(--muted)', marginBottom: '10px' }}>
                Sua resposta define a próxima etapa da linha de produção.
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                <button onClick={pipelineTestSuccess} style={{
                  padding: '8px 16px', borderRadius: '8px',
                  background: 'rgba(255,255,255,0.9)', color: '#111',
                  border: 'none', cursor: 'pointer', fontWeight: 600, fontSize: '13px',
                }}>Funcionou</button>
                <button onClick={() => setShowFailInput(true)} style={{
                  padding: '8px 16px', borderRadius: '8px',
                  background: 'transparent', color: 'rgba(var(--ov), 0.75)',
                  border: '1px solid rgba(var(--ov), 0.15)', cursor: 'pointer',
                  fontWeight: 500, fontSize: '13px',
                }}>Não funcionou</button>
                <button onClick={askHowToTest} disabled={isBusy} style={{
                  padding: '8px 12px', borderRadius: '8px',
                  background: 'transparent', color: 'var(--muted)',
                  border: 'none', cursor: isBusy ? 'not-allowed' : 'pointer',
                  fontSize: '13px', opacity: isBusy ? 0.4 : 1,
                }}>Não sei como testar</button>
              </div>
            </div>
          )}

          {/* TESTANDO: feedback de falha */}
          {pipeline.stage === 'testando' && showFailInput && (
            <div style={{
              padding: '12px 14px', borderRadius: '10px',
              background: 'rgba(var(--ov), 0.03)',
              border: '1px solid rgba(var(--ov), 0.08)',
              display: 'flex', flexDirection: 'column', gap: '8px',
            }}>
              <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--fg)' }}>
                Descreva o problema
              </div>
              <textarea
                value={failFeedback}
                onChange={e => setFailFeedback(e.target.value)}
                placeholder="Ex: O botão não aparece, dá erro no console…"
                autoFocus rows={3}
                style={{
                  width: '100%', padding: '10px 12px', borderRadius: '8px', resize: 'none',
                  background: 'var(--input)', color: 'var(--fg)',
                  border: '1px solid rgba(var(--ov), 0.12)',
                  fontSize: '13px', lineHeight: 1.5, boxSizing: 'border-box', outline: 'none',
                }}
              />
              <div style={{ display: 'flex', gap: '8px' }}>
                <button onClick={() => { setShowFailInput(false); setFailFeedback('') }} style={{
                  padding: '8px 14px', borderRadius: '8px',
                  background: 'transparent', color: 'var(--muted)',
                  border: '1px solid rgba(var(--ov), 0.1)', cursor: 'pointer', fontSize: '13px',
                }}>Voltar</button>
                <button onClick={pipelineTestFailure} disabled={!failFeedback.trim()} style={{
                  flex: 1, padding: '8px 0', borderRadius: '8px',
                  background: failFeedback.trim() ? 'rgba(255,255,255,0.9)' : 'var(--card2)',
                  color: failFeedback.trim() ? 'var(--z900)' : 'var(--muted)',
                  border: 'none',
                  cursor: failFeedback.trim() ? 'pointer' : 'not-allowed',
                  fontWeight: 600, fontSize: '13px',
                }}>Tentar novamente com mais info</button>
              </div>
            </div>
          )}

          {/* SUGERINDO */}
          {pipeline.stage === 'sugerindo' && (
            <div style={{
              padding: '10px 14px', borderRadius: '10px',
              background: 'rgba(var(--ov), 0.03)',
              border: '1px solid rgba(var(--ov), 0.07)',
              fontSize: '13px', color: 'var(--muted)',
            }}>
              {isBusy ? 'Sugerindo melhorias…' : 'Aguardando sugestões…'}
            </div>
          )}

          {/* MELHORIAS: checkboxes */}
          {pipeline.stage === 'melhorias' && !awaitingAdvance && (
            <div style={{
              padding: '12px 14px', borderRadius: '10px',
              background: 'rgba(var(--ov), 0.03)',
              border: '1px solid rgba(var(--ov), 0.08)',
              display: 'flex', flexDirection: 'column', gap: '8px',
            }}>
              <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.06em' }}>
                Selecione as melhorias
              </div>
              {suggestions.length === 0 ? (
                <div style={{ fontSize: '12px', color: 'var(--muted)', opacity: 0.8, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '8px', padding: '4px 0' }}>
                  <span>Nenhuma sugestão — parse não encontrou lista.</span>
                  <button onClick={pipelineRetrySuggestions} style={{
                    padding: '6px 14px', borderRadius: '7px',
                    border: '1px solid rgba(var(--ov), 0.15)', cursor: 'pointer',
                    background: 'rgba(var(--ov), 0.06)', color: 'var(--muted)',
                    fontSize: '12px', fontWeight: 600,
                  }}><Icon name="refresh" /> Tentar novamente</button>
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1px', maxHeight: '200px', overflowY: 'auto' }}>
                  {suggestions.map((s, idx) => {
                    const isExpanded = expandedSuggIds.has(s.id)
                    const hasDesc = !!s.description
                    const btnCtrl = {
                      background: 'none', border: 'none', cursor: 'pointer',
                      padding: '2px 3px', color: 'var(--muted)', fontSize: '11px', lineHeight: 1,
                    }
                    return (
                      <div key={s.id} style={{
                        display: 'flex', alignItems: 'flex-start',
                        background: s.selected ? 'rgba(var(--ov), 0.06)' : 'transparent',
                        borderLeft: `2px solid ${s.selected ? 'rgba(var(--ov), 0.4)' : 'transparent'}`,
                        borderRadius: '6px', transition: 'all 0.12s',
                      }}>
                        <button onClick={() => toggleSuggestion(s.id)} style={{
                          flex: 1, textAlign: 'left', padding: '8px 6px 8px 8px',
                          background: 'none', border: 'none',
                          color: s.selected ? 'var(--fg)' : 'var(--muted)',
                          fontSize: '12px', lineHeight: 1.4, cursor: 'pointer',
                        }}>
                          <div style={{ display: 'flex', alignItems: 'flex-start', gap: '7px' }}>
                            <span style={{ opacity: 0.6, flexShrink: 0, marginTop: '1px' }}>{s.selected ? <Icon name="checked" /> : <Icon name="unchecked" />}</span>
                            <div>
                              <div style={{ fontWeight: 600 }}>{s.title}</div>
                              {hasDesc && isExpanded && (
                                <div style={{ fontSize: '11px', opacity: 0.7, marginTop: '3px', lineHeight: 1.45 }}>
                                  {s.description}
                                </div>
                              )}
                            </div>
                          </div>
                        </button>
                        <div style={{ display: 'flex', flexDirection: 'column', paddingTop: '5px', paddingRight: '4px', gap: '1px' }}>
                          {hasDesc && (
                            <button onClick={() => setExpandedSuggIds(prev => { const n = new Set(prev); n.has(s.id) ? n.delete(s.id) : n.add(s.id); return n })} style={{ ...btnCtrl, color: isExpanded ? '#a78bfa' : 'var(--muted)' }} title="Ver descrição">
                              {isExpanded ? <Icon name="chevron-up" /> : <Icon name="chevron-down" />}
                            </button>
                          )}
                          <button onClick={() => dispatch({ type: 'PIPELINE_REORDER_SUGGESTION', key: tabKey, id: s.id, direction: 'up' })} disabled={idx === 0} style={{ ...btnCtrl, opacity: idx === 0 ? 0.3 : 1 }} title="Mover para cima"><Icon name="arrow-up" /></button>
                          <button onClick={() => dispatch({ type: 'PIPELINE_REORDER_SUGGESTION', key: tabKey, id: s.id, direction: 'down' })} disabled={idx === suggestions.length - 1} style={{ ...btnCtrl, opacity: idx === suggestions.length - 1 ? 0.3 : 1 }} title="Mover para baixo"><Icon name="arrow-down" /></button>
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
              {(() => {
                const totalWords = selectedSuggestions.reduce((acc, s) => {
                  const w = str => str ? str.trim().split(/\s+/).filter(Boolean).length : 0
                  return acc + w(s.title) + w(s.description)
                }, 0)
                return (
                  <div style={{ display: 'flex', gap: '8px', paddingTop: '2px' }}>
                    <button onClick={pipelineImplementSelected} disabled={selectedSuggestions.length === 0} style={{
                      flex: 1, padding: '9px 12px', borderRadius: '8px',
                      cursor: selectedSuggestions.length ? 'pointer' : 'not-allowed',
                      background: selectedSuggestions.length ? 'rgba(255,255,255,0.9)' : 'var(--card2)',
                      color: selectedSuggestions.length ? 'var(--z900)' : 'var(--muted)',
                      border: 'none',
                      fontWeight: 600, fontSize: '13px',
                    }}>
                      {selectedSuggestions.length > 0
                        ? `Implementar ${selectedSuggestions.length} • ~${totalWords} palavras`
                        : 'Implementar selecionadas'}
                    </button>
                    <button onClick={pipelineFinalize} style={{
                      padding: '9px 14px', borderRadius: '8px',
                      border: '1px solid rgba(var(--ov), 0.1)', cursor: 'pointer',
                      background: 'transparent', color: 'var(--muted)', fontSize: '13px',
                    }}>Pular</button>
                  </div>
                )
              })()}
            </div>
          )}

          {/* MELHORIAS: aguardando advance */}
          {pipeline.stage === 'melhorias' && awaitingAdvance && (
            <div style={{
              padding: '12px 14px', borderRadius: '10px',
              background: 'rgba(var(--ov), 0.03)',
              border: '1px solid rgba(var(--ov), 0.08)',
            }}>
              <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--t-green2)', marginBottom: '10px' }}>
                Melhorias implementadas
              </div>
              <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                <button onClick={pipelineNextRound} style={{
                  padding: '8px 16px', borderRadius: '8px', cursor: 'pointer',
                  background: 'transparent', color: 'rgba(var(--ov), 0.75)',
                  border: '1px solid rgba(var(--ov), 0.15)', fontSize: '13px', fontWeight: 500,
                }}>Mais melhorias</button>
                <button onClick={pipelineFinalize} style={{
                  padding: '8px 16px', borderRadius: '8px', cursor: 'pointer',
                  background: 'rgba(255,255,255,0.9)', color: '#111',
                  border: 'none', fontSize: '13px', fontWeight: 700,
                }}>Finalizar</button>
              </div>
            </div>
          )}

          {/* FINALIZADO */}
          {pipeline.stage === 'finalizado' && (
            <div style={{
              padding: '12px 14px', borderRadius: '10px',
              background: 'rgba(var(--ov), 0.03)',
              border: '1px solid rgba(var(--ov), 0.08)',
              display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap',
            }}>
              <span style={{ flex: 1, fontSize: '13px', color: 'var(--t-green2)', fontWeight: 600 }}>
                Concluído com sucesso
              </span>
              <button onClick={exitPipeline} style={{
                padding: '8px 16px', borderRadius: '8px', cursor: 'pointer',
                background: 'rgba(255,255,255,0.9)', color: '#111',
                border: 'none', fontSize: '13px', fontWeight: 600,
              }}>Fechar</button>
            </div>
          )}

          {/* ── Editor de prompts da pipeline ── */}
          <div style={{ borderTop: '1px solid rgba(var(--ov), 0.06)', paddingTop: '10px', marginTop: '2px' }}>
            <button
              onClick={() => setShowPromptEditor(v => !v)}
              style={{
                background: 'none', border: 'none', cursor: 'pointer',
                fontSize: '11px', color: showPromptEditor ? 'rgba(var(--ov), 0.6)' : 'rgba(var(--ov), 0.3)',
                display: 'flex', alignItems: 'center', gap: '4px',
                padding: '2px 0',
                transition: 'color 0.15s',
              }}
              onMouseEnter={e => e.currentTarget.style.color = 'rgba(var(--ov), 0.6)'}
              onMouseLeave={e => e.currentTarget.style.color = showPromptEditor ? 'rgba(var(--ov), 0.6)' : 'rgba(var(--ov), 0.3)'}
            >
              <Icon name="edit" /> {showPromptEditor ? 'Ocultar' : 'Editar'} prompts da pipeline
            </button>

            {showPromptEditor && (
              <div style={{
                marginTop: '10px',
                border: '1px solid rgba(var(--ov), 0.1)',
                borderRadius: '10px',
                padding: '12px',
                background: 'rgba(0,0,0,0.2)',
                display: 'flex', flexDirection: 'column', gap: '12px',
              }}>
                <div style={{ fontSize: '11px', color: 'rgba(var(--ov), 0.4)', fontWeight: 600, letterSpacing: '0.05em', textTransform: 'uppercase' }}>
                  Prompts da pipeline — {tab.name}
                </div>
                {Object.keys(DEFAULT_PROMPTS).map(key => {
                  const isCustom = draftPrompts[key] !== undefined && draftPrompts[key] !== DEFAULT_PROMPTS[key]
                  return (
                    <div key={key} style={{ display: 'flex', flexDirection: 'column', gap: '5px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                        <span style={{ fontSize: '11px', fontWeight: 600, color: isCustom ? '#93c5fd' : 'rgba(var(--ov), 0.45)', flex: 1 }}>
                          {PROMPT_LABELS[key]}
                          {isCustom && <span style={{ marginLeft: '6px', fontSize: '10px', opacity: 0.7 }}><Icon name="sparkles" /> customizado</span>}
                        </span>
                        {isCustom && (
                          <button
                            onClick={() => resetPrompt(key)}
                            title="Restaurar padrão"
                            style={{
                              background: 'none', border: 'none', cursor: 'pointer',
                              fontSize: '10px', color: 'rgba(var(--ov), 0.35)',
                              padding: '2px 4px', borderRadius: '4px',
                              transition: 'color 0.15s',
                            }}
                            onMouseEnter={e => e.currentTarget.style.color = '#fca5a5'}
                            onMouseLeave={e => e.currentTarget.style.color = 'rgba(var(--ov), 0.35)'}
                          ><Icon name="undo" /> padrão</button>
                        )}
                      </div>
                      <textarea
                        value={draftPrompts[key] !== undefined ? draftPrompts[key] : DEFAULT_PROMPTS[key]}
                        onChange={e => handlePromptChange(key, e.target.value)}
                        rows={Math.min(6, (draftPrompts[key] || DEFAULT_PROMPTS[key]).split('\n').length + 1)}
                        style={{
                          width: '100%', boxSizing: 'border-box',
                          background: 'rgba(var(--ov), 0.04)',
                          border: `1px solid ${isCustom ? 'rgba(59,130,246,0.35)' : 'rgba(var(--ov), 0.08)'}`,
                          borderRadius: '7px', padding: '8px 10px',
                          color: 'var(--fg)', fontSize: '11px', lineHeight: 1.5,
                          resize: 'vertical', outline: 'none',
                          fontFamily: 'inherit',
                          transition: 'border-color 0.15s',
                        }}
                        onFocus={e => e.currentTarget.style.borderColor = 'rgba(59,130,246,0.6)'}
                        onBlur={e => e.currentTarget.style.borderColor = isCustom ? 'rgba(59,130,246,0.35)' : 'rgba(var(--ov), 0.08)'}
                        placeholder={DEFAULT_PROMPTS[key]}
                      />
                    </div>
                  )
                })}
                <div style={{ fontSize: '10px', color: 'rgba(var(--ov), 0.25)', fontStyle: 'italic' }}>
                  Alterações salvas automaticamente por projeto.
                </div>
              </div>
            )}
          </div>

          {/* ── Override manual de estágio ── */}
          <div style={{ borderTop: '1px solid rgba(var(--ov), 0.06)', paddingTop: '10px', marginTop: '2px' }}>
            {!editingStage ? (
              <button
                onClick={() => setEditingStage(true)}
                style={{
                  background: 'none', border: 'none', cursor: 'pointer',
                  fontSize: '11px', color: 'rgba(var(--ov), 0.3)',
                  display: 'flex', alignItems: 'center', gap: '4px',
                  padding: '2px 0',
                  transition: 'color 0.15s',
                }}
                onMouseEnter={e => e.currentTarget.style.color = 'rgba(var(--ov), 0.55)'}
                onMouseLeave={e => e.currentTarget.style.color = 'rgba(var(--ov), 0.3)'}
              >
                <Icon name="edit" /> Alterar estágio manualmente
              </button>
            ) : (
              <div style={{
                border: '1px solid rgba(var(--ov), 0.12)',
                borderRadius: '10px',
                padding: '10px',
                background: 'rgba(0,0,0,0.25)',
              }}>
                <div style={{
                  display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                  marginBottom: '8px',
                }}>
                  <span style={{ fontSize: '11px', color: 'rgba(var(--ov), 0.45)', fontWeight: 600 }}>
                    Selecione o novo estágio:
                  </span>
                  <button
                    onClick={() => setEditingStage(false)}
                    style={{
                      background: 'none', border: 'none', cursor: 'pointer',
                      fontSize: '13px', color: 'rgba(var(--ov), 0.35)', lineHeight: 1, padding: '0 2px',
                    }}
                  ><Icon name="x" /></button>
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
                  {STAGES.map(s => {
                    const isCurrent = pipeline.stage === s.key
                    return (
                      <button
                        key={s.key}
                        onClick={() => !isCurrent && overrideStage(s.key)}
                        style={{
                          display: 'flex', alignItems: 'center', gap: '5px',
                          padding: '6px 11px', borderRadius: '8px',
                          background: isCurrent ? s.bg : 'rgba(var(--ov), 0.04)',
                          color: isCurrent ? s.color : 'rgba(var(--ov), 0.45)',
                          border: `1px solid ${isCurrent ? s.border : 'rgba(var(--ov), 0.1)'}`,
                          cursor: isCurrent ? 'default' : 'pointer',
                          fontSize: '12px', fontWeight: isCurrent ? 700 : 500,
                          transition: 'all 0.15s',
                          opacity: isCurrent ? 1 : 0.8,
                        }}
                        onMouseEnter={e => { if (!isCurrent) { e.currentTarget.style.background = `color-mix(in srgb, ${s.bg} 33%, transparent)`; e.currentTarget.style.color = s.color; e.currentTarget.style.borderColor = s.border + '88' } }}
                        onMouseLeave={e => { if (!isCurrent) { e.currentTarget.style.background = 'rgba(var(--ov), 0.04)'; e.currentTarget.style.color = 'rgba(var(--ov), 0.45)'; e.currentTarget.style.borderColor = 'rgba(var(--ov), 0.1)' } }}
                      >
                        <span style={{ fontSize: '13px' }}>{s.icon}</span>
                        <span>{s.label}</span>
                        {isCurrent && <span style={{ fontSize: '10px', opacity: 0.7 }}><Icon name="check" /></span>}
                      </button>
                    )
                  })}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

// ── Histórico de pipelines concluídos ────────────────────────────────────────
function PipelineHistory() {
  const [history, setHistory] = useState(null)
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api('/api/pipeline/history')
      setHistory(res.history || [])
    } catch { setHistory([]) } finally { setLoading(false) }
  }, [])

  function toggle() {
    if (!open && history === null) load()
    setOpen(v => !v)
  }

  function formatDate(ts) {
    if (!ts) return '—'
    const d = new Date(ts * 1000)
    const pad = n => String(n).padStart(2, '0')
    return `${pad(d.getDate())}/${pad(d.getMonth() + 1)} ${pad(d.getHours())}:${pad(d.getMinutes())}`
  }

  function formatDuration(entry) {
    if (!entry.started_at || !entry.finished_at) return null
    const sec = Math.round(entry.finished_at - entry.started_at)
    if (sec < 60) return `${sec}s`
    const min = Math.floor(sec / 60)
    if (min < 60) return `${min}min`
    return `${Math.floor(min / 60)}h ${min % 60}min`
  }

  return (
    <div style={{ border: '1px solid var(--border)', borderRadius: '11px', overflow: 'hidden' }}>
      <button onClick={toggle} style={{
        width: '100%', display: 'flex', alignItems: 'center', gap: '10px',
        padding: '11px 13px', background: 'var(--card)', color: 'var(--muted)',
        border: 'none', cursor: 'pointer', fontSize: '13px', fontWeight: 600, textAlign: 'left',
      }}>
        <span style={{ fontSize: '15px' }}><Icon name="scroll" /></span>
        <span style={{ flex: 1 }}>Histórico de pipelines concluídos</span>
        {history !== null && (
          <span style={{ fontSize: '11px', opacity: 0.5 }}>{history.length} registros</span>
        )}
        <span style={{ fontSize: '11px', opacity: 0.4 }}>{open ? <Icon name="chevron-up" /> : <Icon name="chevron-down" />}</span>
      </button>

      {open && (
        <div style={{ borderTop: '1px solid var(--border)' }}>
          {loading ? (
            <div style={{ padding: '16px', textAlign: 'center', fontSize: '13px', color: 'var(--muted)' }}>Carregando…</div>
          ) : !history || history.length === 0 ? (
            <div style={{ padding: '16px', textAlign: 'center', fontSize: '13px', color: 'var(--muted)' }}>Nenhum pipeline concluído ainda.</div>
          ) : (
            <div style={{ maxHeight: '320px', overflowY: 'auto' }}>
              {[...history].reverse().map((entry, i) => {
                const dur = formatDuration(entry)
                const stages = entry.stages_completed || []
                return (
                  <div key={i} style={{
                    padding: '10px 13px',
                    borderBottom: i < history.length - 1 ? '1px solid rgba(var(--ov), 0.05)' : 'none',
                    display: 'flex', flexDirection: 'column', gap: '4px',
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span style={{ fontSize: '13px', fontWeight: 700, color: 'var(--t-green2)', flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        <Icon name="party" /> {entry.project_name || entry.key || 'Projeto'}
                      </span>
                      {dur && <span style={{ fontSize: '11px', color: 'var(--muted)', flexShrink: 0 }}><Icon name="timer" /> {dur}</span>}
                      <span style={{ fontSize: '11px', color: 'var(--muted)', flexShrink: 0 }}>{formatDate(entry.finished_at)}</span>
                    </div>
                    {entry.task && (
                      <div style={{ fontSize: '12px', color: 'var(--muted)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        {entry.task.slice(0, 80)}{entry.task.length > 80 ? '…' : ''}
                      </div>
                    )}
                    {stages.length > 0 && (
                      <div style={{ display: 'flex', gap: '4px', flexWrap: 'wrap', marginTop: '2px' }}>
                        {stages.map(s => {
                          const st = STAGES.find(x => x.key === s)
                          return st ? (
                            <span key={s} style={{
                              fontSize: '10px', padding: '1px 6px', borderRadius: '6px',
                              background: 'rgba(var(--ov), 0.07)', color: 'var(--muted)',
                            }}>{st.icon} {st.label}</span>
                          ) : null
                        })}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ── Tela principal ────────────────────────────────────────────────────────────
export default function PipelineManagerScreen({ active }) {
  const { state, dispatch } = useApp()
  const { tabs, tabOrder, tabGroups, tabGroupAssign, tabGroupOrder } = state

  const [search, setSearch] = useState('')
  const [filterStage, setFilterStage] = useState(null)
  const [groupBy, setGroupBy] = useState('stage') // 'none' | 'stage' | 'group'
  const [sortBy, setSortBy] = useState('oldest') // 'oldest' | 'newest' | 'stage'
  const [selectedKeys, setSelectedKeys] = useState(new Set())
  const [collapsedGroups, setCollapsedGroups] = useState(new Set())
  const [expandedKeys, setExpandedKeys] = useState(new Set())

  // Todos os projetos com pipeline ativo
  const allActive = tabOrder
    .filter(key => tabs[key]?.pipeline?.active)
    .map(key => [key, tabs[key]])

  // Lista filtrada + ordenada
  const filtered = allActive
    .filter(([key, tab]) => {
      if (filterStage && tab.pipeline?.stage !== filterStage) return false
      if (search.trim()) {
        const q = search.toLowerCase()
        return (tab.name || '').toLowerCase().includes(q) || (tab.path || '').toLowerCase().includes(q)
      }
      return true
    })
    .sort(([, a], [, b]) => {
      if (sortBy === 'newest') return (b.pipeline?.startedAt || 0) - (a.pipeline?.startedAt || 0)
      if (sortBy === 'oldest') return (a.pipeline?.startedAt || 0) - (b.pipeline?.startedAt || 0)
      if (sortBy === 'stage') return STAGES.findIndex(s => s.key === a.pipeline?.stage) - STAGES.findIndex(s => s.key === b.pipeline?.stage)
      return 0
    })

  function toggleExpand(key) {
    setExpandedKeys(prev => {
      const next = new Set(prev)
      next.has(key) ? next.delete(key) : next.add(key)
      return next
    })
  }

  function toggleSelect(key) {
    setSelectedKeys(prev => {
      const next = new Set(prev)
      next.has(key) ? next.delete(key) : next.add(key)
      return next
    })
  }

  function selectAll() { setSelectedKeys(new Set(filtered.map(([k]) => k))) }
  function clearSelection() { setSelectedKeys(new Set()) }

  function closeSelected() {
    selectedKeys.forEach(key => dispatch({ type: 'PIPELINE_EXIT', key }))
    setSelectedKeys(new Set())
  }

  function toggleGroup(key) {
    setCollapsedGroups(prev => {
      const next = new Set(prev)
      next.has(key) ? next.delete(key) : next.add(key)
      return next
    })
  }

  function openPicker() {
    dispatch({ type: 'SET_PIPELINE_PENDING', value: true })
    dispatch({ type: 'SET_SCREEN', screen: 'picker' })
  }

  // Renderiza linhas — flat, agrupado por etapa ou agrupado por grupo de abas
  function renderRows(items) {
    // ── Flat ──────────────────────────────────────────────────────────────────
    if (groupBy === 'none') {
      return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
          {items.map(([key]) => (
            <PipelineRow
              key={key} tabKey={key}
              selected={selectedKeys.has(key)}
              onToggleSelect={toggleSelect}
              expanded={expandedKeys.has(key)}
              onToggleExpand={toggleExpand}
            />
          ))}
        </div>
      )
    }

    // ── Agrupado por etapa ────────────────────────────────────────────────────
    if (groupBy === 'stage') {
      return STAGES.map(stage => {
        const group = items.filter(([, tab]) => tab.pipeline?.stage === stage.key)
        if (group.length === 0) return null
        const isCollapsed = collapsedGroups.has(stage.key)
        return (
          <div key={stage.key} style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
            <button
              onClick={() => toggleGroup(stage.key)}
              style={{
                display: 'flex', alignItems: 'center', gap: '7px',
                padding: '5px 2px', background: 'transparent', border: 'none',
                cursor: 'pointer', color: stage.color, fontSize: '12px', fontWeight: 700,
                textAlign: 'left',
              }}
            >
              <span style={{ fontSize: '10px', opacity: 0.6 }}>{isCollapsed ? <Icon name="chevron-right" /> : <Icon name="chevron-down" />}</span>
              <span style={{ fontSize: '13px' }}>{stage.icon}</span>
              <span>{stage.label}</span>
              <span style={{
                background: stage.bg, color: stage.color,
                border: `1px solid ${stage.border}`,
                borderRadius: '9px', padding: '1px 8px', fontSize: '10px', fontWeight: 700,
              }}>{group.length}</span>
            </button>
            {!isCollapsed && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '5px', paddingLeft: '4px' }}>
                {group.map(([key]) => (
                  <PipelineRow
                    key={key} tabKey={key}
                    selected={selectedKeys.has(key)}
                    onToggleSelect={toggleSelect}
                    expanded={expandedKeys.has(key)}
                    onToggleExpand={toggleExpand}
                  />
                ))}
              </div>
            )}
          </div>
        )
      }).filter(Boolean)
    }

    // ── Agrupado por grupo de abas ────────────────────────────────────────────
    if (groupBy === 'group') {
      const orderedGroupIds = tabGroupOrder || []
      const sections = orderedGroupIds
        .map(groupId => {
          const grp = (tabGroups || {})[groupId]
          if (!grp) return null
          const groupItems = items.filter(([key]) => (tabGroupAssign || {})[key] === groupId)
          if (groupItems.length === 0) return null
          return { groupId, grp, groupItems }
        })
        .filter(Boolean)

      const ungrouped = items.filter(([key]) => !(tabGroupAssign || {})[key])

      const renderSection = (sectionKey, label, color, icon, sectionItems) => {
        const isCollapsed = collapsedGroups.has(sectionKey)
        return (
          <div key={sectionKey} style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
            <button
              onClick={() => toggleGroup(sectionKey)}
              style={{
                display: 'flex', alignItems: 'center', gap: '7px',
                padding: '5px 2px', background: 'transparent', border: 'none',
                cursor: 'pointer', fontSize: '12px', fontWeight: 700,
                textAlign: 'left', color: 'var(--fg)',
              }}
            >
              <span style={{ fontSize: '10px', opacity: 0.4 }}>{isCollapsed ? <Icon name="chevron-right" /> : <Icon name="chevron-down" />}</span>
              {/* Bolinha colorida do grupo */}
              <span style={{
                width: 10, height: 10, borderRadius: '50%', flexShrink: 0,
                background: color,
                boxShadow: `0 0 0 2px ${color}44`,
              }} />
              <span style={{ color: 'var(--fg)' }}>{label}</span>
              <span style={{
                background: `${color}22`,
                color: color,
                border: `1px solid ${color}55`,
                borderRadius: '9px', padding: '1px 8px', fontSize: '10px', fontWeight: 700,
              }}>{sectionItems.length}</span>
            </button>
            {!isCollapsed && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '5px', paddingLeft: '4px' }}>
                {sectionItems.map(([key]) => (
                  <div key={key} style={{ borderLeft: `2px solid ${color}66`, paddingLeft: '6px' }}>
                    <PipelineRow
                      tabKey={key}
                      selected={selectedKeys.has(key)}
                      onToggleSelect={toggleSelect}
                      expanded={expandedKeys.has(key)}
                      onToggleExpand={toggleExpand}
                    />
                  </div>
                ))}
              </div>
            )}
          </div>
        )
      }

      return (
        <>
          {sections.map(({ groupId, grp, groupItems }) =>
            renderSection(groupId, grp.name, grp.color || '#6b7280', null, groupItems)
          )}
          {ungrouped.length > 0 &&
            renderSection('__ungrouped__', 'Sem grupo', '#6b7280', null, ungrouped)
          }
        </>
      )
    }

    return null
  }

  return (
    <div className={'scr' + (active ? ' on' : '')} id="pipeline-manager">

      {/* ── Cabeçalho ── */}
      <div style={{
        padding: '12px 14px 10px',
        borderBottom: '1px solid var(--border)',
        display: 'flex', flexDirection: 'column', gap: '9px',
        flexShrink: 0,
      }}>
        {/* Título + botão novo */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <span style={{ fontSize: '20px' }}><Icon name="factory" /></span>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: '15px', fontWeight: 800, color: 'var(--fg)' }}>Linha de Produção</div>
            <div style={{ fontSize: '11px', color: 'var(--muted)', marginTop: '1px' }}>
              {allActive.length === 0
                ? 'Nenhum projeto ativo'
                : `${allActive.length} projeto${allActive.length > 1 ? 's' : ''} em andamento`}
            </div>
          </div>
          <button onClick={openPicker} style={{
            fontSize: '12px', padding: '7px 14px', borderRadius: '10px',
            background: 'var(--blue-dim)', color: 'var(--t-blue2)',
            border: '1px solid #3b82f6', cursor: 'pointer', fontWeight: 700,
          }}>+ Novo</button>
        </div>

        {allActive.length > 0 && (
          <>
            {/* Summary bar */}
            <SummaryBar items={allActive} filterStage={filterStage} onFilter={setFilterStage} />

            {/* Pesquisa + agrupar */}
            <div style={{ display: 'flex', gap: '7px', alignItems: 'center' }}>
              <div style={{ flex: 1, position: 'relative' }}>
                <span style={{
                  position: 'absolute', left: '9px', top: '50%', transform: 'translateY(-50%)',
                  fontSize: '12px', opacity: 0.35, pointerEvents: 'none',
                }}><Icon name="search" /></span>
                <input
                  value={search}
                  onChange={e => setSearch(e.target.value)}
                  placeholder="Pesquisar projetos…"
                  style={{
                    width: '100%', padding: '7px 28px 7px 28px',
                    borderRadius: '8px', background: 'var(--input)',
                    color: 'var(--fg)', border: '1px solid var(--border)',
                    fontSize: '12px', outline: 'none', boxSizing: 'border-box',
                  }}
                />
                {search && (
                  <button onClick={() => setSearch('')} style={{
                    position: 'absolute', right: '8px', top: '50%', transform: 'translateY(-50%)',
                    background: 'none', border: 'none', color: 'var(--muted)',
                    cursor: 'pointer', fontSize: '11px', padding: 0, lineHeight: 1,
                  }}><Icon name="x" /></button>
                )}
              </div>
              {/* Botões de agrupamento: nenhum / por etapa / por grupo */}
              <div style={{ display: 'flex', borderRadius: '8px', overflow: 'hidden', border: '1px solid var(--border)', flexShrink: 0 }}>
                {[
                  { key: 'none',  label: '⊟',   title: 'Sem agrupamento' },
                  { key: 'stage', label: '⊞ Etapa', title: 'Agrupar por etapa' },
                  { key: 'group', label: '⊞ Grupo', title: 'Agrupar por grupo de abas' },
                ].map(opt => (
                  <button
                    key={opt.key}
                    onClick={() => setGroupBy(opt.key)}
                    title={opt.title}
                    style={{
                      padding: '7px 9px', fontSize: '11px',
                      background: groupBy === opt.key ? 'var(--blue-dim)' : 'var(--card)',
                      color: groupBy === opt.key ? '#93c5fd' : 'var(--muted)',
                      border: 'none',
                      borderRight: opt.key !== 'group' ? '1px solid var(--border)' : 'none',
                      cursor: 'pointer', fontWeight: 600, whiteSpace: 'nowrap',
                      transition: 'all 0.15s',
                    }}
                  >{opt.label}</button>
                ))}
              </div>

              {/* #3: Ordenação */}
              <select
                value={sortBy}
                onChange={e => setSortBy(e.target.value)}
                style={{
                  padding: '7px 8px', borderRadius: '8px', fontSize: '11px',
                  background: 'var(--card)', color: 'var(--muted)',
                  border: '1px solid var(--border)',
                  cursor: 'pointer', fontWeight: 600, outline: 'none',
                  appearance: 'none', WebkitAppearance: 'none',
                  paddingRight: '22px',
                  backgroundImage: 'url("data:image/svg+xml,%3Csvg xmlns=\'http://www.w3.org/2000/svg\' width=\'10\' height=\'6\'%3E%3Cpath d=\'M0 0l5 6 5-6z\' fill=\'%23888\'/%3E%3C/svg%3E")',
                  backgroundRepeat: 'no-repeat',
                  backgroundPosition: 'right 6px center',
                }}
              >
                <option value="oldest">Mais antigo</option>
                <option value="newest">Mais recente</option>
                <option value="stage">≡ Por etapa</option>
              </select>
            </div>

            {/* Batch bar */}
            {selectedKeys.size > 0 && (
              <div style={{
                display: 'flex', alignItems: 'center', gap: '7px',
                padding: '7px 11px', borderRadius: '9px',
                background: 'rgba(59,130,246,0.08)',
                border: '1px solid rgba(59,130,246,0.25)',
              }}>
                <span style={{ flex: 1, fontSize: '12px', color: 'var(--t-blue2)', fontWeight: 600 }}>
                  {selectedKeys.size} selecionado{selectedKeys.size > 1 ? 's' : ''}
                </span>
                <button onClick={selectAll} style={{
                  fontSize: '11px', padding: '3px 9px', borderRadius: '6px',
                  background: 'rgba(var(--ov), 0.06)', color: 'var(--muted)',
                  border: '1px solid var(--border)', cursor: 'pointer',
                }}>Todos ({filtered.length})</button>
                <button onClick={closeSelected} style={{
                  fontSize: '11px', padding: '3px 9px', borderRadius: '6px',
                  background: 'var(--red-dim)', color: 'var(--t-red2)',
                  border: '1px solid #ef4444', cursor: 'pointer', fontWeight: 600,
                }}><Icon name="x" /> Fechar pipeline</button>
                <button onClick={clearSelection} style={{
                  fontSize: '11px', padding: '3px 7px', borderRadius: '6px',
                  background: 'transparent', color: 'var(--muted)',
                  border: '1px solid var(--border)', cursor: 'pointer',
                }}><Icon name="x" /></button>
              </div>
            )}
          </>
        )}
      </div>

      {/* ── Conteúdo ── */}
      <div style={{
        flex: 1, overflowY: 'auto',
        padding: '12px',
        display: 'flex', flexDirection: 'column', gap: '10px',
      }}>
        {allActive.length === 0 ? (
          <div style={{
            display: 'flex', flexDirection: 'column',
            alignItems: 'center', justifyContent: 'center',
            gap: '12px', padding: '48px 20px', textAlign: 'center',
          }}>
            <span style={{ fontSize: '36px', opacity: 0.25 }}><Icon name="factory" /></span>
            <div style={{ fontSize: '14px', fontWeight: 600, color: 'var(--muted)' }}>
              Nenhum projeto em linha de produção
            </div>
            <div style={{ fontSize: '12px', color: 'var(--muted)', opacity: 0.6, maxWidth: '220px', lineHeight: 1.5 }}>
              Abra um projeto e ative a Linha de Produção para vê-lo aqui.
            </div>
            <button onClick={openPicker} style={{
              padding: '10px 22px', borderRadius: '9px',
              background: 'rgba(var(--ov), 0.07)', color: 'var(--fg)',
              border: '1px solid rgba(var(--ov), 0.12)', cursor: 'pointer',
              fontWeight: 600, fontSize: '13px', marginTop: '4px',
            }}>Iniciar Linha de Produção</button>
          </div>
        ) : filtered.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '24px', fontSize: '13px', color: 'var(--muted)' }}>
            Nenhum projeto corresponde ao filtro.{' '}
            <button onClick={() => { setSearch(''); setFilterStage(null) }} style={{
              background: 'none', border: 'none', color: 'var(--t-blue2)',
              cursor: 'pointer', fontSize: '13px', textDecoration: 'underline',
            }}>Limpar filtros</button>
          </div>
        ) : (
          renderRows(filtered)
        )}

        <PipelineHistory />
      </div>
    </div>
  )
}
