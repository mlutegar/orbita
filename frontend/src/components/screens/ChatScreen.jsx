import React, { useEffect, useState, useRef } from 'react'
import { useApp } from '../../context/AppContext'
import { api, T } from '../../api'
import MessageLog from '../chat/MessageLog'
import PermissionPanel from '../chat/PermissionPanel'
import QuickPromptsBar from '../chat/QuickPromptsBar'
import StagedFileChip from '../chat/StagedFileChip'
import InputBar from '../chat/InputBar'
import useSwipeClose from '../../hooks/useSwipeClose'
import PortConflictBanner from '../chat/PortConflictBanner'
import ProjectPortsBar from '../chat/ProjectPortsBar'
import FilePreviewModal from '../chat/FilePreviewModal'
import SessionFilesPanel from '../chat/SessionFilesPanel'
import PipelineStatusBar from '../chat/PipelineStatusBar'
import SuggestionsPanel from '../chat/SuggestionsPanel'
import { parseSuggestions } from '../../utils/parseSuggestions'

const GEMINI_MODELS = [
  { value: 'gemini-2.0-flash',          label: 'Gemini 2.0 Flash',         sub: 'rápido · $0,075/M' },
  { value: 'gemini-2.0-flash-thinking', label: 'Gemini 2.0 Flash Thinking', sub: 'raciocínio · $0,075/M' },
  { value: 'gemini-2.5-flash',          label: 'Gemini 2.5 Flash',          sub: '$0,15/M' },
  { value: 'gemini-2.5-pro',            label: 'Gemini 2.5 Pro',            sub: 'mais capaz · $1,25/M' },
  { value: 'gemini-1.5-pro',            label: 'Gemini 1.5 Pro',            sub: '$1,25/M' },
  { value: 'gemini-1.5-flash',          label: 'Gemini 1.5 Flash',          sub: '$0,075/M' },
]

export default function ChatScreen({ active }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs, tabOrder, autoOn, autoLevel, backend, geminiModel } = state
  const [editingUrl, setEditingUrl] = useState(false)
  const [urlDraft, setUrlDraft] = useState('')
  const menuOpen = state.menuOpen
  const [modeOpen, setModeOpen] = useState(false)
  const menuSwipe = useSwipeClose(() => dispatch({ type: 'SET_MENU', open: false }))
  const modeSwipe = useSwipeClose(() => setModeOpen(false))
  const [modelPickerOpen, setModelPickerOpen] = useState(false)
  const [switchingModel, setSwitchingModel] = useState(false)
  const urlInputRef = useRef(null)
  const activeTab = activeKey ? tabs[activeKey] : null
  const planOn = activeTab?.planOn ?? false
  const pipeline = activeTab?.pipeline

  // ── Fechar aba ──────────────────────────────────────────────────────────
  function closeTab() {
    if (!activeTab) return
    if (activeTab.busy && !confirm('O Claude ainda está trabalhando. Fechar mesmo assim?')) return
    api('/api/close', { key: activeKey }).catch(() => {})
  }

  function newTab() {
    dispatch({ type: 'SET_OPENING_NEW', value: true })
    dispatch({ type: 'SET_SCREEN', screen: 'picker' })
  }

  function openUsage() {
    if (window.__openUsage) window.__openUsage()
  }

  function togglePlan() {
    if (!activeKey) return
    const v = !planOn
    dispatch({ type: 'SET_PLAN', key: activeKey, on: v })
    api('/api/plan', { key: activeKey, on: v })
  }

  function setAutoLevel(level) {
    const on = level !== 'perguntar'
    dispatch({ type: 'SET_AUTO', on, level })
    api('/api/auto', { level })
  }

  function clearChat() {
    if (!activeTab) return
    if (!confirm('Limpar a conversa desta aba? O Claude vai esquecer o histórico deste projeto.')) return
    const updated = { ...activeTab, permId: null, busy: false }
    dispatch({ type: 'UPSERT_TAB', tab: { ...updated, items: [{ type: 'sys', text: '🧹 limpando...' }] } })
    api('/api/clear', { key: activeKey }).catch(() => {})
  }

  function interrupt() {
    if (!activeTab) return
    if (activeTab.permId) {
      dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, permId: null } })
    }
    const it = { type: 'sys', text: '⏹ parando...' }
    dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, items: [...(activeTab.items || []), it] } })
    api('/api/interrupt', { key: activeKey }).catch(() => {})
  }

  // ── Pipeline: ativar plan mode quando pipeline inicia ───────────────────
  useEffect(() => {
    if (!pipeline?.active || pipeline.stage !== 'criando_plano' || !activeKey) return
    if (!activeTab?.planOn) {
      dispatch({ type: 'SET_PLAN', key: activeKey, on: true })
      api('/api/plan', { key: activeKey, on: true })
    }
  }, [pipeline?.active, activeKey]) // eslint-disable-line react-hooks/exhaustive-deps

  // ── Pipeline: auto-avançar stages automáticos quando Claude termina ─────
  useEffect(() => {
    if (!pipeline?.awaitingAdvance || !activeKey) return
    const { stage } = pipeline
    const key = activeKey

    if (stage === 'implementando') {
      // Auto: vai para sugerindo e envia prompt
      dispatch({ type: 'PIPELINE_SET_STAGE', key, stage: 'sugerindo' })
      api('/api/send', { key, text: 'Sugere melhorias?' })
    }
    if (stage === 'sugerindo') {
      // Auto: parseia sugestões e vai para melhorias
      const suggestions = parseSuggestions(activeTab?.items || [])
      dispatch({ type: 'PIPELINE_SET_SUGGESTIONS', key, suggestions })
      dispatch({ type: 'PIPELINE_SET_STAGE', key, stage: 'melhorias' })
    }
    if (stage === 'finalizado') {
      dispatch({ type: 'PIPELINE_SET_AWAITING', key, value: false })
    }
    // 'criando_plano' e 'melhorias': aguardam ação do usuário
  }, [pipeline?.awaitingAdvance, pipeline?.stage]) // eslint-disable-line react-hooks/exhaustive-deps

  // ── Pipeline: funções de controle ───────────────────────────────────────
  function advanceToPipeline() {
    if (!activeKey) return
    dispatch({ type: 'PIPELINE_SET_STAGE', key: activeKey, stage: 'implementando' })
    api('/api/plan', { key: activeKey, on: false })
    api('/api/send', { key: activeKey, text: 'Implemente' })
  }

  function exitPipeline() {
    if (!activeKey) return
    if (activeTab?.planOn) {
      dispatch({ type: 'SET_PLAN', key: activeKey, on: false })
      api('/api/plan', { key: activeKey, on: false })
    }
    dispatch({ type: 'PIPELINE_EXIT', key: activeKey })
  }

  function pipelineImplementSelected() {
    if (!pipeline || !activeKey) return
    const selected = pipeline.suggestions.filter(s => s.selected)
    if (!selected.length) return
    const list = selected.map((s, i) => `${i + 1}. ${s.text}`).join('; ')
    dispatch({ type: 'PIPELINE_SET_AWAITING', key: activeKey, value: false })
    api('/api/send', { key: activeKey, text: `Implemente as melhorias: ${list}` })
  }

  function pipelineNextRound() {
    if (!activeKey) return
    dispatch({ type: 'PIPELINE_SET_STAGE', key: activeKey, stage: 'sugerindo' })
    api('/api/send', { key: activeKey, text: 'Sugere mais melhorias ou otimizações?' })
  }

  function pipelineFinalize() {
    if (!activeKey) return
    dispatch({ type: 'PIPELINE_SET_STAGE', key: activeKey, stage: 'finalizado' })
    api('/api/send', { key: activeKey, text: 'Finalizado, dê commit em tudo e dê push' })
  }

  // Ctrl+V paste image
  useEffect(() => {
    async function handlePaste(e) {
      if (!activeTab) return
      const items = e.clipboardData?.items
      if (!items) return
      for (const item of items) {
        if (item.type.startsWith('image/')) {
          e.preventDefault()
          const blob = item.getAsFile()
          if (!blob) continue
          try {
            const fd = new FormData()
            fd.append('file', blob, 'colado.png')
            const r = await fetch('/api/paste?t=' + encodeURIComponent(T), { method: 'POST', body: fd })
            const j = await r.json()
            if (j.ok) {
              dispatch({ type: 'SET_STAGED_FILE', file: { name: j.name, path: j.path } })
            } else {
              const it = { type: 'error', text: 'Erro ao colar imagem: ' + (j.error || '') }
              dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, items: [...(activeTab.items || []), it] } })
            }
          } catch (err) {
            const it = { type: 'error', text: 'Erro ao colar: ' + err }
            dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, items: [...(activeTab.items || []), it] } })
          }
          break
        }
      }
    }
    document.addEventListener('paste', handlePaste)
    return () => document.removeEventListener('paste', handlePaste)
  }, [activeTab, dispatch])

  const weburl = activeTab?.weburl || null
  const title = activeTab?.name || 'Claude'

  function openUrlEdit() {
    setUrlDraft(weburl || '')
    setEditingUrl(true)
    setTimeout(() => urlInputRef.current?.focus(), 50)
  }

  async function saveUrl() {
    const url = urlDraft.trim()
    if (!activeTab) return
    setEditingUrl(false)
    dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, weburl: url || null } })
    await api('/api/weburl', { key: activeKey, url })
  }

  function closeMenu() { dispatch({ type: 'SET_MENU', open: false }) }

  async function switchModel(model) {
    if (!activeTab || switchingModel) return
    setSwitchingModel(true)
    setModelPickerOpen(false)
    try {
      await api('/api/switch_model', { model, key: activeKey })
      dispatch({ type: 'SET_GEMINI_MODEL', model })
    } catch (e) {
      console.error('Erro ao trocar modelo', e)
    } finally {
      setSwitchingModel(false)
    }
  }

  return (
    <div
      className={'scr' + (active ? ' on' : '')}
      id="chat"
    >
      {/* ── Top bar ───────────────────────────────────────────────────── */}
      <div className="top">
        {editingUrl ? (
          <div className="url-edit-row">
            <input
              ref={urlInputRef}
              className="txt"
              placeholder="http://100.x.x.x:5173"
              value={urlDraft}
              onChange={e => setUrlDraft(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') saveUrl(); if (e.key === 'Escape') setEditingUrl(false) }}
            />
            <button onClick={saveUrl} style={{ background: 'var(--green)' }}>✓</button>
            <button onClick={() => setEditingUrl(false)} style={{ background: 'var(--gray)' }}>✕</button>
          </div>
        ) : (
          <>
            {(() => {
              const { tabGroupAssign = {}, tabGroups = {} } = state
              const activeGroup = tabGroupAssign?.[activeKey] && tabGroups?.[tabGroupAssign[activeKey]]
              return activeGroup ? (
                <span
                  className="chat-group-indicator"
                  style={{ background: activeGroup.color }}
                  title={`Grupo: ${activeGroup.name}`}
                />
              ) : null
            })()}
            <div className="title">{title}</div>

            {/* Badge de backend — mostra qual IA está ativa */}
            {backend === 'antigravity' ? (
              <button
                onClick={() => setModelPickerOpen(true)}
                title={`Gemini — toque para trocar modelo\nAtual: ${geminiModel}`}
                style={{
                  fontSize: '11px', fontWeight: 700, padding: '2px 7px',
                  borderRadius: '10px', background: '#1a6b3c', color: '#5eead4',
                  whiteSpace: 'nowrap', cursor: 'pointer', flexShrink: 0,
                  border: 'none', lineHeight: 1.4,
                  opacity: switchingModel ? 0.6 : 1,
                }}
              >
                {switchingModel ? '⟳' : '✦'} {geminiModel?.replace('gemini-', 'G').replace(/-/g, ' ')}
              </button>
            ) : (
              <span
                title="Claude SDK"
                style={{
                  fontSize: '11px', fontWeight: 700, padding: '2px 7px',
                  borderRadius: '10px', background: '#2d1f4e', color: '#c084fc',
                  whiteSpace: 'nowrap', cursor: 'default', flexShrink: 0,
                }}
              >
                ◆ Claude
              </span>
            )}

            {/* Link rápido para o front, quando definido */}
            {weburl && (
              <a className="web-chip" href={weburl} target="_blank" rel="noopener">
                🌐
              </a>
            )}

            {/* Botão de Modo (Plan/Auto) — compacto, abre mini-sheet */}
            <button
              className="mode-chip"
              onClick={() => setModeOpen(true)}
              title="Modo de permissão / Plan"
              style={{ marginLeft: 'auto' }}
            >
              {planOn
                ? '📋 Plan'
                : autoLevel === 'tudo'
                  ? '⚡ Auto'
                  : autoLevel === 'edicoes'
                    ? '✏️ Edições'
                    : '🔒 Perguntar'}
            </button>

            {/* Botão de parar — visível apenas quando ocupado */}
            {activeTab?.busy && (
              <button
                className="icon-btn amber-btn"
                onClick={interrupt}
                title="Interromper"
                style={{ fontSize: '16px' }}
              >■</button>
            )}
          </>
        )}
      </div>

      {/* ── Mini-sheet de Modo (Plan / Auto) ───────────────────────────── */}
      {modeOpen && (
        <div className="menu-overlay" onClick={() => setModeOpen(false)}>
          <div className="menu-sheet" onClick={e => e.stopPropagation()} {...modeSwipe}>
            <div className="menu-handle" />
            <div className="menu-section-title">Plan</div>
            <button
              className="menu-item"
              onClick={() => { togglePlan(); setModeOpen(false) }}
            >
              📋 {planOn ? 'Desligar Plan mode' : 'Ligar Plan mode (só ler/planejar)'}
            </button>

            {!planOn && (
              <>
                <div className="menu-section-title">Aprovação automática</div>
                {[
                  { level: 'perguntar', icon: '🔒', label: 'Pedir permissão para tudo' },
                  { level: 'edicoes',   icon: '✏️', label: 'Auto-aprovar edições de arquivo' },
                  { level: 'tudo',      icon: '⚡', label: 'Auto-aprovar tudo' },
                ].map(({ level, icon, label }) => (
                  <button
                    key={level}
                    className={'menu-item' + (autoLevel === level ? ' menu-item--active' : '')}
                    onClick={() => { setAutoLevel(level); setModeOpen(false) }}
                  >
                    {icon} {label} {autoLevel === level ? '✓' : ''}
                  </button>
                ))}
              </>
            )}
          </div>
        </div>
      )}

      {/* ── Bottom-sheet de opções ─────────────────────────────────────── */}
      {menuOpen && (
        <div className="menu-overlay" onClick={closeMenu}>
          <div className="menu-sheet" onClick={e => e.stopPropagation()} {...menuSwipe}>
            <div className="menu-handle" />

            {weburl ? (
              <a className="menu-item" href={weburl} target="_blank" rel="noopener">
                🌐 Abrir front-end
              </a>
            ) : null}
            <button className="menu-item" onClick={() => { closeMenu(); openUrlEdit() }}>
              {weburl ? '✏️ Editar URL do front' : '📌 Definir URL do front'}
            </button>

            {backend === 'antigravity' && (
              <>
                <div className="menu-section-title">Gemini</div>
                <button className="menu-item" onClick={() => { closeMenu(); setModelPickerOpen(true) }}>
                  ✦ Trocar modelo ({geminiModel?.replace('gemini-', 'G').replace(/-/g, ' ')})
                </button>
              </>
            )}

            <div className="menu-section-title">Aba</div>
            <button
              className="menu-item"
              onClick={() => { closeMenu(); dispatch({ type: 'SET_SCREEN', screen: 'terminal' }) }}
            >
              🖥 Terminal do projeto {activeTab?.termRunning ? '● ' : ''}
            </button>
            <button className="menu-item" onClick={() => { closeMenu(); newTab() }}>
              ＋ Nova aba
            </button>
            <button
              className="menu-item"
              onClick={() => { closeMenu(); dispatch({ type: 'SET_SCREEN', screen: 'session_history' }) }}
            >
              📚 Sessões anteriores
            </button>
            <button
              className="menu-item"
              onClick={() => { closeMenu(); dispatch({ type: 'SET_SCREEN', screen: 'prompt_history' }) }}
            >
              📜 Histórico de prompts
            </button>
            <button className="menu-item" onClick={() => { closeMenu(); openUsage() }}>
              💰 Ver uso / custo
            </button>

            <div className="menu-section-title">Ações</div>
            <button className="menu-item menu-item--warn" onClick={() => { closeMenu(); interrupt() }}>
              ■ Interromper Claude
            </button>
            <button className="menu-item" onClick={() => { closeMenu(); clearChat() }}>
              🧹 Limpar conversa
            </button>
            {activeKey && (
              <a
                className="menu-item"
                href={`/api/export?key=${encodeURIComponent(activeKey)}&t=${encodeURIComponent(T)}`}
                download
                onClick={closeMenu}
              >
                📤 Exportar conversa (.md)
              </a>
            )}
            {activeTab && (
              <button className="menu-item menu-item--danger" onClick={() => { closeMenu(); closeTab() }}>
                ✕ Fechar esta aba
              </button>
            )}
          </div>
        </div>
      )}

      {/* ── Model picker sheet (Gemini) ────────────────────────────────── */}
      {modelPickerOpen && (
        <div className="menu-overlay" onClick={() => setModelPickerOpen(false)}>
          <div className="menu-sheet" onClick={e => e.stopPropagation()}>
            <div className="menu-handle" />
            <div className="menu-section-title" style={{ textAlign: 'center', fontSize: '14px', marginBottom: '4px' }}>
              ✦ Trocar modelo Gemini
            </div>
            {GEMINI_MODELS.map(m => (
              <button
                key={m.value}
                className={'menu-item' + (geminiModel === m.value ? ' menu-item--active' : '')}
                onClick={() => switchModel(m.value)}
                style={{
                  display: 'flex', flexDirection: 'column', alignItems: 'flex-start',
                  gap: '2px', paddingTop: '12px', paddingBottom: '12px',
                  background: geminiModel === m.value ? 'rgba(94,234,212,0.08)' : undefined,
                  borderLeft: geminiModel === m.value ? '3px solid #5eead4' : '3px solid transparent',
                }}
              >
                <span style={{ fontWeight: geminiModel === m.value ? 700 : 400 }}>
                  {geminiModel === m.value ? '✓ ' : ''}{m.label}
                </span>
                <span style={{ fontSize: '12px', color: 'var(--muted)', fontWeight: 400 }}>{m.sub}</span>
              </button>
            ))}
            <div style={{ padding: '8px 16px', fontSize: '12px', color: 'var(--muted)', textAlign: 'center' }}>
              Trocar modelo reinicia a sessão desta aba
            </div>
          </div>
        </div>
      )}

      <PipelineStatusBar onAdvance={advanceToPipeline} onExit={exitPipeline} />
      <ProjectPortsBar />
      <PortConflictBanner />
      <SessionFilesPanel />
      <MessageLog />
      <PermissionPanel />
      <SuggestionsPanel
        onImplement={pipelineImplementSelected}
        onNextRound={pipelineNextRound}
        onFinalize={pipelineFinalize}
      />
      <QuickPromptsBar />
      <StagedFileChip />
      <InputBar />
      <FilePreviewModal />
    </div>
  )
}
