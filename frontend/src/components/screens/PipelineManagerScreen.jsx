import React, { useState, useEffect, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'

const STAGES = [
  { key: 'criando_plano', label: 'Criar Plano',       icon: '📋', bg: '#1e3a5f', color: '#93c5fd', border: '#3b82f6' },
  { key: 'implementando', label: 'Implementar',        icon: '⚙️', bg: '#431407', color: '#fdba74', border: '#ea580c' },
  { key: 'testando',      label: 'Testar',             icon: '🧪', bg: '#1a1a2e', color: '#c084fc', border: '#7c3aed' },
  { key: 'sugerindo',     label: 'Sugerir Melhorias',  icon: '💡', bg: '#422006', color: '#fde68a', border: '#d97706' },
  { key: 'melhorias',     label: 'Impl. Melhorias',    icon: '✅', bg: '#2e1065', color: '#d8b4fe', border: '#7c3aed' },
  { key: 'finalizado',    label: 'Finalizar',          icon: '🎉', bg: '#052e16', color: '#86efac', border: '#16a34a' },
]

// ── #8: Contador de tempo no estágio atual ────────────────────────────────────
function useElapsed(startedAt) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 30000) // atualiza a cada 30s
    return () => clearInterval(id)
  }, [])
  if (!startedAt) return null
  const sec = Math.floor((now - startedAt) / 1000)
  if (sec < 60) return `${sec}s`
  const min = Math.floor(sec / 60)
  if (min < 60) return `${min}min`
  return `${Math.floor(min / 60)}h ${min % 60}min`
}

// ── #2: Preview da última mensagem do Claude ──────────────────────────────────
function LastMessagePreview({ items }) {
  const last = [...(items || [])].reverse().find(it => it.type === 'assistant' && it.text)
  if (!last) return null
  const text = (last.text || '').replace(/\n+/g, ' ').trim()
  if (!text) return null
  return (
    <div style={{
      fontSize: '12px', color: 'var(--muted)',
      lineHeight: 1.5, padding: '8px 10px',
      background: 'rgba(255,255,255,0.03)',
      borderRadius: '8px',
      borderLeft: '2px solid rgba(255,255,255,0.1)',
      overflow: 'hidden',
      display: '-webkit-box',
      WebkitLineClamp: 2,
      WebkitBoxOrient: 'vertical',
    }}>
      {text.slice(0, 200)}{text.length > 200 ? '…' : ''}
    </div>
  )
}

// ── Card de pipeline por projeto ──────────────────────────────────────────────
function PipelineCard({ tabKey }) {
  const { state, dispatch } = useApp()
  const tab = state.tabs[tabKey]
  const pipeline = tab?.pipeline
  const [failFeedback, setFailFeedback] = useState('')
  const [showFailInput, setShowFailInput] = useState(false)
  const [promptText, setPromptText] = useState('')
  const elapsed = useElapsed(pipeline?.startedAt)

  if (!tab || !pipeline?.active) return null

  const stageIdx = STAGES.findIndex(s => s.key === pipeline.stage)
  const stage = STAGES[stageIdx] || { label: pipeline.stage, icon: '▶', bg: '#1a1a1a', color: '#fff', border: '#444' }
  const isBusy = tab.busy
  const { awaitingAdvance, suggestions = [] } = pipeline
  const selectedSuggestions = suggestions.filter(s => s.selected)

  // ── Ações ────────────────────────────────────────────────────────────────
  function goToChat() {
    dispatch({ type: 'SWITCH_TAB', key: tabKey })
    dispatch({ type: 'SET_SCREEN', screen: 'chat' })
  }

  // #3: Interromper direto no card
  function interrupt() {
    api('/api/interrupt', { key: tabKey }).catch(() => {})
  }

  function advanceToPipeline() {
    dispatch({ type: 'PIPELINE_SET_STAGE', key: tabKey, stage: 'implementando' })
    api('/api/plan', { key: tabKey, on: false })
    api('/api/send', { key: tabKey, text: 'Implemente' })
  }

  function pipelineTestSuccess() {
    dispatch({ type: 'PIPELINE_SET_STAGE', key: tabKey, stage: 'sugerindo' })
    api('/api/send', { key: tabKey, text: 'Sugere melhorias?' })
  }

  function pipelineTestFailure() {
    if (!failFeedback.trim()) return
    const items = tab?.items || []
    const firstUser = items.find(it => it.type === 'user')
    const originalTask = firstUser?.text || ''
    dispatch({ type: 'PIPELINE_SET_STAGE', key: tabKey, stage: 'criando_plano' })
    dispatch({ type: 'SET_PLAN', key: tabKey, on: true })
    api('/api/plan', { key: tabKey, on: true })
    const enriched = [
      'A implementação anterior não funcionou corretamente.',
      originalTask ? `\nTarefa original: ${originalTask}` : '',
      `\nProblema encontrado: ${failFeedback.trim()}`,
      '\n\nRevise o plano e proponha uma correção.',
    ].join('')
    api('/api/send', { key: tabKey, text: enriched })
    setFailFeedback('')
    setShowFailInput(false)
  }

  function askHowToTest() {
    api('/api/send', { key: tabKey, text: 'Como eu testo essa funcionalidade no frontend?' })
  }

  function pipelineImplementSelected() {
    const selected = (pipeline.suggestions || []).filter(s => s.selected)
    if (!selected.length) return
    const list = selected.map((s, i) => `${i + 1}. ${s.text}`).join('; ')
    dispatch({ type: 'PIPELINE_SET_AWAITING', key: tabKey, value: false })
    api('/api/send', { key: tabKey, text: `Implemente as melhorias: ${list}` })
  }

  function toggleSuggestion(id) {
    dispatch({ type: 'PIPELINE_TOGGLE_SUGGESTION', key: tabKey, id })
  }

  function pipelineNextRound() {
    dispatch({ type: 'PIPELINE_SET_STAGE', key: tabKey, stage: 'sugerindo' })
    api('/api/send', { key: tabKey, text: 'Sugere mais melhorias ou otimizações?' })
  }

  function pipelineFinalize() {
    dispatch({ type: 'PIPELINE_SET_STAGE', key: tabKey, stage: 'finalizado' })
    api('/api/send', { key: tabKey, text: 'Finalizado, dê commit em tudo e dê push' })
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

  return (
    <div style={{
      background: 'var(--card)',
      border: `1px solid ${stage.border}`,
      borderRadius: '14px',
      overflow: 'hidden',
      display: 'flex',
      flexDirection: 'column',
    }}>
      {/* ── Cabeçalho ── */}
      <div style={{
        background: stage.bg,
        borderBottom: `1px solid ${stage.border}`,
        padding: '12px 14px',
        display: 'flex',
        flexDirection: 'column',
        gap: '8px',
      }}>
        {/* Linha 1: ícone + nome + badges + botões */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <span style={{ fontSize: '20px', flexShrink: 0 }}>{stage.icon}</span>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ fontSize: '14px', fontWeight: 800, color: stage.color, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
              {tab.name}
            </div>
            <div style={{ fontSize: '11px', color: stage.color, opacity: 0.6, marginTop: '1px', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
              {tab.path || ''}
            </div>
          </div>

          {/* #3: Botão interromper — só quando busy */}
          {isBusy && (
            <button
              onClick={interrupt}
              title="Interromper Claude"
              style={{
                fontSize: '13px', padding: '4px 10px', borderRadius: '8px',
                background: '#7f1d1d', color: '#fca5a5',
                border: '1px solid #ef4444', cursor: 'pointer',
                fontWeight: 700, flexShrink: 0,
              }}
            >■ Stop</button>
          )}

          {tab.permId && !isBusy && (
            <span style={{
              fontSize: '11px', padding: '3px 8px', borderRadius: '10px',
              background: '#7f1d1d', color: '#fca5a5',
              fontWeight: 600, flexShrink: 0,
            }}>⚠ permissão</span>
          )}

          <button
            onClick={goToChat}
            style={{
              fontSize: '12px', padding: '5px 10px', borderRadius: '8px',
              background: 'rgba(255,255,255,0.08)', color: 'rgba(255,255,255,0.7)',
              border: '1px solid rgba(255,255,255,0.15)', cursor: 'pointer',
              whiteSpace: 'nowrap', flexShrink: 0,
            }}
          >Chat →</button>

          <button
            onClick={exitPipeline}
            title="Cancelar pipeline"
            style={{
              fontSize: '12px', padding: '5px 8px', borderRadius: '8px',
              background: 'transparent', color: 'rgba(255,255,255,0.35)',
              border: '1px solid rgba(255,255,255,0.1)', cursor: 'pointer',
              flexShrink: 0,
            }}
          >✕</button>
        </div>

        {/* Barra de progresso */}
        <div style={{ display: 'flex', gap: '3px' }}>
          {STAGES.map((s, i) => {
            const done = i < stageIdx
            const isActive = i === stageIdx
            return (
              <div key={s.key} style={{ flex: 1 }}>
                <div style={{
                  height: isActive ? '5px' : '3px',
                  borderRadius: '3px',
                  background: isActive ? stage.color : done ? 'rgba(255,255,255,0.35)' : 'rgba(255,255,255,0.1)',
                  transition: 'all 0.3s',
                }} />
              </div>
            )
          })}
        </div>

        {/* Etapa + tarefa + #8 tempo */}
        <div style={{ display: 'flex', alignItems: 'baseline', gap: '6px', fontSize: '11px', color: stage.color, opacity: 0.8 }}>
          <span>Etapa {stageIdx + 1}/{STAGES.length} — {stage.label}</span>
          {elapsed && (
            <span style={{ opacity: 0.6, flexShrink: 0 }}>· {elapsed}</span>
          )}
          {pipeline.task && (
            <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', opacity: 0.7 }}>
              · &quot;{pipeline.task.slice(0, 50)}{pipeline.task.length > 50 ? '…' : ''}&quot;
            </span>
          )}
        </div>
      </div>

      {/* ── Área de ações + preview ── */}
      <div style={{ padding: '12px 14px', display: 'flex', flexDirection: 'column', gap: '10px' }}>

        {/* #2: Preview da última mensagem */}
        <LastMessagePreview items={tab.items} />

        {/* CRIANDO_PLANO */}
        {pipeline.stage === 'criando_plano' && (
          <>
            {awaitingAdvance && !isBusy ? (
              <button
                onClick={advanceToPipeline}
                style={{
                  width: '100%', padding: '12px', borderRadius: '10px',
                  background: '#14532d', color: '#4ade80',
                  border: '1px solid #16a34a', cursor: 'pointer',
                  fontWeight: 700, fontSize: '14px',
                }}
              >⚙️ Implementar →</button>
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
                <button
                  onClick={sendFreePrompt}
                  disabled={!promptText.trim() || isBusy}
                  style={{
                    padding: '10px 14px', borderRadius: '8px',
                    background: promptText.trim() && !isBusy ? '#3b82f6' : 'var(--card2)',
                    color: promptText.trim() && !isBusy ? '#fff' : 'var(--muted)',
                    border: 'none', cursor: promptText.trim() && !isBusy ? 'pointer' : 'not-allowed',
                    fontWeight: 700, fontSize: '14px',
                  }}
                >↑</button>
              </div>
            )}
          </>
        )}

        {/* IMPLEMENTANDO */}
        {pipeline.stage === 'implementando' && (
          <div style={{ textAlign: 'center', padding: '8px 0', fontSize: '13px', color: '#fdba74', opacity: 0.85 }}>
            {isBusy ? '⚙️ Claude está implementando…' : '⚙️ Aguardando implementação…'}
          </div>
        )}

        {/* TESTANDO: botões */}
        {pipeline.stage === 'testando' && !showFailInput && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <div style={{ fontSize: '12px', color: '#a78bfa', textAlign: 'center' }}>
              🧪 Teste a implementação no seu app
            </div>
            <div style={{ display: 'flex', gap: '8px' }}>
              <button
                onClick={pipelineTestSuccess}
                style={{
                  flex: 1, padding: '11px 0', borderRadius: '10px',
                  background: '#052e16', color: '#4ade80',
                  border: '2px solid #16a34a', cursor: 'pointer',
                  fontWeight: 700, fontSize: '13px',
                }}
              >✅ Funcionou!</button>
              <button
                onClick={() => setShowFailInput(true)}
                style={{
                  flex: 1, padding: '11px 0', borderRadius: '10px',
                  background: '#3b0764', color: '#f472b6',
                  border: '2px solid #9d174d', cursor: 'pointer',
                  fontWeight: 700, fontSize: '13px',
                }}
              >❌ Não funcionou</button>
            </div>
            <button
              onClick={askHowToTest}
              disabled={isBusy}
              style={{
                width: '100%', padding: '9px 0', borderRadius: '10px',
                background: 'rgba(124,58,237,0.12)', color: '#a78bfa',
                border: '1px solid rgba(124,58,237,0.3)',
                cursor: isBusy ? 'not-allowed' : 'pointer',
                fontWeight: 600, fontSize: '13px', opacity: isBusy ? 0.5 : 1,
              }}
            >❓ Não sei como testar</button>
          </div>
        )}

        {/* TESTANDO: feedback de falha */}
        {pipeline.stage === 'testando' && showFailInput && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <div style={{ fontSize: '13px', fontWeight: 700, color: '#f472b6' }}>
              ❌ Descreva o problema:
            </div>
            <textarea
              value={failFeedback}
              onChange={e => setFailFeedback(e.target.value)}
              placeholder="Ex: O botão não aparece, dá erro no console…"
              autoFocus
              rows={3}
              style={{
                width: '100%', padding: '10px 12px',
                borderRadius: '8px', resize: 'none',
                background: 'var(--input)', color: 'var(--fg)',
                border: '1px solid #7c3aed',
                fontSize: '13px', lineHeight: 1.5,
                boxSizing: 'border-box', outline: 'none',
              }}
            />
            <div style={{ display: 'flex', gap: '8px' }}>
              <button
                onClick={() => { setShowFailInput(false); setFailFeedback('') }}
                style={{
                  padding: '9px 14px', borderRadius: '8px',
                  background: 'var(--card2)', color: 'var(--muted)',
                  border: '1px solid var(--border)', cursor: 'pointer', fontSize: '13px',
                }}
              >Voltar</button>
              <button
                onClick={pipelineTestFailure}
                disabled={!failFeedback.trim()}
                style={{
                  flex: 1, padding: '9px 0', borderRadius: '8px',
                  background: failFeedback.trim() ? '#3b0764' : 'var(--card2)',
                  color: failFeedback.trim() ? '#f472b6' : 'var(--muted)',
                  border: `1px solid ${failFeedback.trim() ? '#9d174d' : 'var(--border)'}`,
                  cursor: failFeedback.trim() ? 'pointer' : 'not-allowed',
                  fontWeight: 700, fontSize: '13px',
                }}
              >↩ Tentar com mais info</button>
            </div>
          </div>
        )}

        {/* SUGERINDO */}
        {pipeline.stage === 'sugerindo' && (
          <div style={{ textAlign: 'center', padding: '8px 0', fontSize: '13px', color: '#fde68a', opacity: 0.85 }}>
            {isBusy ? '💡 Claude está sugerindo melhorias…' : '💡 Aguardando sugestões…'}
          </div>
        )}

        {/* MELHORIAS: checkboxes */}
        {pipeline.stage === 'melhorias' && !awaitingAdvance && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
            <div style={{ fontSize: '11px', fontWeight: 700, color: '#a78bfa', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
              Selecione as melhorias:
            </div>
            {suggestions.length === 0 ? (
              <div style={{ fontSize: '12px', color: 'var(--muted)', padding: '8px 0' }}>
                Nenhuma sugestão — tente pedir manualmente no chat.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '2px', maxHeight: '140px', overflowY: 'auto' }}>
                {suggestions.map(s => (
                  <button
                    key={s.id}
                    onClick={() => toggleSuggestion(s.id)}
                    style={{
                      textAlign: 'left', padding: '7px 10px',
                      background: s.selected ? 'rgba(124,58,237,0.15)' : 'transparent',
                      borderLeft: s.selected ? '3px solid #7c3aed' : '3px solid transparent',
                      border: 'none', borderBottom: '1px solid rgba(255,255,255,0.05)',
                      color: s.selected ? '#d8b4fe' : 'var(--muted)',
                      fontSize: '12px', lineHeight: 1.4, cursor: 'pointer', width: '100%',
                    }}
                  >
                    <span style={{ marginRight: '8px' }}>{s.selected ? '☑' : '☐'}</span>
                    {s.text}
                  </button>
                ))}
              </div>
            )}
            <div style={{ display: 'flex', gap: '8px', marginTop: '4px' }}>
              <button
                onClick={pipelineImplementSelected}
                disabled={selectedSuggestions.length === 0}
                style={{
                  flex: 1, padding: '10px',
                  borderRadius: '10px', border: 'none',
                  cursor: selectedSuggestions.length ? 'pointer' : 'not-allowed',
                  background: selectedSuggestions.length ? '#2e1065' : 'var(--card2)',
                  color: selectedSuggestions.length ? '#c084fc' : 'var(--muted)',
                  fontWeight: 700, fontSize: '13px',
                  outline: selectedSuggestions.length ? '1px solid #7c3aed' : 'none',
                }}
              >
                Implementar {selectedSuggestions.length > 0 ? `${selectedSuggestions.length} selecionada${selectedSuggestions.length > 1 ? 's' : ''}` : 'selecionadas'}
              </button>
              <button
                onClick={pipelineFinalize}
                style={{
                  padding: '10px 14px', borderRadius: '10px',
                  border: '1px solid var(--border)', cursor: 'pointer',
                  background: 'var(--card2)', color: 'var(--muted)', fontSize: '13px',
                }}
              >Pular</button>
            </div>
          </div>
        )}

        {/* MELHORIAS: aguardando advance */}
        {pipeline.stage === 'melhorias' && awaitingAdvance && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
            <span style={{ flex: 1, fontSize: '13px', color: '#86efac', fontWeight: 600 }}>
              ✓ Melhorias implementadas!
            </span>
            <button
              onClick={pipelineNextRound}
              style={{
                padding: '8px 14px', borderRadius: '10px', cursor: 'pointer',
                background: '#422006', color: '#fde68a',
                border: '1px solid #d97706', fontSize: '13px', fontWeight: 600,
              }}
            >Mais melhorias?</button>
            <button
              onClick={pipelineFinalize}
              style={{
                padding: '8px 14px', borderRadius: '10px', cursor: 'pointer',
                background: '#052e16', color: '#4ade80',
                border: '1px solid #16a34a', fontSize: '13px', fontWeight: 700,
              }}
            >Finalizar ✓</button>
          </div>
        )}

        {/* FINALIZADO */}
        {pipeline.stage === 'finalizado' && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
            <span style={{ flex: 1, fontSize: '14px', color: '#86efac', fontWeight: 700 }}>
              🎉 Concluído!
            </span>
            <button
              onClick={exitPipeline}
              style={{
                padding: '8px 14px', borderRadius: '10px', cursor: 'pointer',
                background: '#052e16', color: '#4ade80',
                border: '1px solid #16a34a', fontSize: '13px', fontWeight: 600,
              }}
            >Fechar pipeline</button>
          </div>
        )}
      </div>
    </div>
  )
}

// ── #9: Histórico de pipelines concluídos ────────────────────────────────────
function PipelineHistory() {
  const [history, setHistory] = useState(null)
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api('/api/pipeline/history')
      setHistory(res.history || [])
    } catch {
      setHistory([])
    } finally {
      setLoading(false)
    }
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
    <div style={{
      border: '1px solid var(--border)',
      borderRadius: '12px',
      overflow: 'hidden',
    }}>
      <button
        onClick={toggle}
        style={{
          width: '100%', display: 'flex', alignItems: 'center', gap: '10px',
          padding: '12px 14px',
          background: 'var(--card)', color: 'var(--muted)',
          border: 'none', cursor: 'pointer', fontSize: '13px', fontWeight: 600,
          textAlign: 'left',
        }}
      >
        <span style={{ fontSize: '16px' }}>📜</span>
        <span style={{ flex: 1 }}>Histórico de pipelines concluídos</span>
        {history !== null && (
          <span style={{ fontSize: '11px', opacity: 0.6 }}>{history.length} registros</span>
        )}
        <span style={{ fontSize: '12px', opacity: 0.5 }}>{open ? '▲' : '▼'}</span>
      </button>

      {open && (
        <div style={{ borderTop: '1px solid var(--border)' }}>
          {loading ? (
            <div style={{ padding: '16px', textAlign: 'center', fontSize: '13px', color: 'var(--muted)' }}>
              Carregando…
            </div>
          ) : !history || history.length === 0 ? (
            <div style={{ padding: '16px', textAlign: 'center', fontSize: '13px', color: 'var(--muted)' }}>
              Nenhum pipeline concluído ainda.
            </div>
          ) : (
            <div style={{ maxHeight: '320px', overflowY: 'auto' }}>
              {[...history].reverse().map((entry, i) => {
                const dur = formatDuration(entry)
                const stages = entry.stages_completed || []
                return (
                  <div
                    key={i}
                    style={{
                      padding: '10px 14px',
                      borderBottom: i < history.length - 1 ? '1px solid rgba(255,255,255,0.05)' : 'none',
                      display: 'flex', flexDirection: 'column', gap: '4px',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span style={{ fontSize: '13px', fontWeight: 700, color: '#86efac', flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        🎉 {entry.project_name || entry.key || 'Projeto'}
                      </span>
                      {dur && (
                        <span style={{ fontSize: '11px', color: 'var(--muted)', flexShrink: 0 }}>⏱ {dur}</span>
                      )}
                      <span style={{ fontSize: '11px', color: 'var(--muted)', flexShrink: 0 }}>
                        {formatDate(entry.finished_at)}
                      </span>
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
                              background: 'rgba(255,255,255,0.07)', color: 'var(--muted)',
                            }}>
                              {st.icon} {st.label}
                            </span>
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
  const { tabs, tabOrder } = state

  const activePipelineKeys = tabOrder.filter(key => tabs[key]?.pipeline?.active)

  function openPicker() {
    dispatch({ type: 'SET_PIPELINE_PENDING', value: true })
    dispatch({ type: 'SET_SCREEN', screen: 'picker' })
  }

  return (
    <div
      className={'scr' + (active ? ' on' : '')}
      id="pipeline-manager"
    >
      {/* Cabeçalho */}
      <div style={{
        padding: '14px 16px 10px',
        borderBottom: '1px solid var(--border)',
        display: 'flex', alignItems: 'center', gap: '10px',
        flexShrink: 0,
      }}>
        <span style={{ fontSize: '20px' }}>🏭</span>
        <div style={{ flex: 1 }}>
          <div style={{ fontSize: '15px', fontWeight: 800, color: 'var(--fg)' }}>
            Linha de Produção
          </div>
          <div style={{ fontSize: '11px', color: 'var(--muted)', marginTop: '1px' }}>
            {activePipelineKeys.length === 0
              ? 'Nenhum projeto ativo'
              : `${activePipelineKeys.length} projeto${activePipelineKeys.length > 1 ? 's' : ''} em andamento`}
          </div>
        </div>
        <button
          onClick={openPicker}
          style={{
            fontSize: '12px', padding: '7px 14px', borderRadius: '10px',
            background: '#1e3a5f', color: '#93c5fd',
            border: '1px solid #3b82f6', cursor: 'pointer',
            fontWeight: 700,
          }}
        >+ Novo</button>
      </div>

      {/* Lista de cards + histórico */}
      <div style={{
        flex: 1, overflowY: 'auto',
        padding: '14px 12px',
        display: 'flex', flexDirection: 'column', gap: '14px',
      }}>
        {activePipelineKeys.length === 0 ? (
          <div style={{
            display: 'flex', flexDirection: 'column',
            alignItems: 'center', justifyContent: 'center',
            gap: '16px', padding: '40px 20px', textAlign: 'center',
          }}>
            <span style={{ fontSize: '48px', opacity: 0.4 }}>🏭</span>
            <div style={{ fontSize: '15px', fontWeight: 700, color: 'var(--muted)' }}>
              Nenhum projeto em linha de produção
            </div>
            <div style={{ fontSize: '13px', color: 'var(--muted)', opacity: 0.7 }}>
              Abra um projeto e ative a Linha de Produção para vê-lo aqui.
            </div>
            <button
              onClick={openPicker}
              style={{
                padding: '12px 24px', borderRadius: '12px',
                background: '#1e3a5f', color: '#93c5fd',
                border: '1px solid #3b82f6', cursor: 'pointer',
                fontWeight: 700, fontSize: '14px', marginTop: '8px',
              }}
            >🚀 Iniciar Linha de Produção</button>
          </div>
        ) : (
          activePipelineKeys.map(key => (
            <PipelineCard key={key} tabKey={key} />
          ))
        )}

        {/* #9: Histórico sempre visível no fundo */}
        <PipelineHistory />
      </div>
    </div>
  )
}
