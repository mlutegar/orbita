import React, { useEffect, useState, useRef } from 'react'
import { Zap, Square } from 'lucide-react'
import { useNetworkQuality } from '../../hooks/useNetworkQuality'
import { useWakeLock } from '../../hooks/useWakeLock'
import { useBusyNotification } from '../../hooks/useBusyNotification'
import { useApp } from '../../context/AppContext'
import { api, T, formatCost } from '../../api'
import MessageLog from '../chat/MessageLog'
import PermissionPanel from '../chat/PermissionPanel'
import QuickPromptsBar from '../chat/QuickPromptsBar'
import StagedFileChip from '../chat/StagedFileChip'
import InputBar from '../chat/InputBar'
import useSwipeClose from '../../hooks/useSwipeClose'
import { withShortcut } from '../../hooks/shortcuts'
import { PortOpenModal } from '../chat/ProjectPortsBar'
import ProjectPortsBar from '../chat/ProjectPortsBar'
import PromptHistoryPanel from '../chat/PromptHistoryPanel'
import FilePreviewModal from '../chat/FilePreviewModal'

import PipelineStatusBar from '../chat/PipelineStatusBar'
import SuggestionsPanel from '../chat/SuggestionsPanel'
import TestModePanel from '../chat/TestModePanel'
import PipelineKickoffPanel from '../chat/PipelineKickoffPanel'
import PromptJumpPanel from '../chat/PromptJumpPanel'
import BrowserPanel from '../BrowserPanel'
import { parseSuggestions } from '../../utils/parseSuggestions'
import { uploadWithProgress, registerUpload, finishUpload } from '../../utils/uploads'
import useChatActions from '../../hooks/useChatActions'
import { useUiActions } from '../../context/UiActionsContext'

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
  const { activeKey, tabs, autoLevel, backend, geminiModel, usageData, sseDisconnected, focusMode } = state
  const [editingUrl, setEditingUrl] = useState(false)
  const [urlDraft, setUrlDraft] = useState('')
  const [openPort, setOpenPort] = useState(null)   // porta do PortOpenModal (inline)
  const [addPortOpen, setAddPortOpen] = useState(false)
  const [modeOpen, setModeOpen] = useState(false)
  const [planConfirmOpen, setPlanConfirmOpen] = useState(false)
  const [planPoints, setPlanPoints] = useState([])
  const modeSwipe = useSwipeClose(() => setModeOpen(false))
  const [moreOpen, setMoreOpen] = useState(false)
  const moreSwipe = useSwipeClose(() => setMoreOpen(false))
  const [modelPickerOpen, setModelPickerOpen] = useState(false)
  const [switchingModel, setSwitchingModel] = useState(false)
  const [switchingProvider, setSwitchingProvider] = useState(false)
  const { slow: networkSlow } = useNetworkQuality()
  const [promptsOpen, setPromptsOpen] = useState(false)
  const logRef = useRef(null)
  const urlInputRef = useRef(null)
  const pasteIdRef = useRef(0)
  const activeTab = activeKey ? tabs[activeKey] : null
  const tabProvider = activeTab?.backend || backend || 'claude'
  useWakeLock(!!activeTab?.busy)
  useBusyNotification(!!activeTab?.busy, activeTab?.name)

  // ── Repetir última tarefa (#2) ───────────────────────────────────────────
  function repeatLastTask() {
    const items = activeTab?.items || []
    const lastUser = [...items].reverse().find(it => it.type === 'user')
    if (lastUser) dispatch({ type: 'SET_PREFILL', text: lastUser.text })
  }

  // ── Template de tarefa (#3) ─────────────────────────────────────────────
  function saveTemplate() {
    const items = activeTab?.items || []
    const lastUser = [...items].reverse().find(it => it.type === 'user')
    if (!lastUser || !activeKey) return
    try { localStorage.setItem(`tab_template_${activeKey}`, lastUser.text) } catch {}
    dispatch({ type: 'SET_FLASH', flash: { text: '⭐ Template salvo para esta aba', kind: 'ok' } })
  }
  function clearTemplate() {
    if (!activeKey) return
    try { localStorage.removeItem(`tab_template_${activeKey}`) } catch {}
    dispatch({ type: 'SET_FLASH', flash: { text: 'Template removido', kind: 'ok' } })
  }
  const hasTemplate = activeKey ? (() => { try { return !!localStorage.getItem(`tab_template_${activeKey}`) } catch { return false } })() : false

  // Lista dos prompts enviados pelo usuário nesta conversa (para o painel de pulo).
  // `pos` acompanha a ordem dos itens type==='user', igual ao userMsgIndices do MessageLog.
  const userPrompts = React.useMemo(() => {
    const out = []
    let pos = 0
    for (const it of (activeTab?.items || [])) {
      if (it.type === 'user') { out.push({ pos, text: it.text || '' }); pos++ }
    }
    return out
  }, [activeTab?.items])
  const planOn = activeTab?.planOn ?? false
  const pipeline = activeTab?.pipeline

  // Ações da aba compartilhadas com o menu global unificado.
  const { interrupt } = useChatActions()
  const { register } = useUiActions()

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

  // ── Pipeline: ativar plan mode quando pipeline inicia ───────────────────
  useEffect(() => {
    if (!pipeline?.active || pipeline.stage !== 'criando_plano' || !activeKey) return
    if (!activeTab?.planOn) {
      dispatch({ type: 'SET_PLAN', key: activeKey, on: true })
      api('/api/plan', { key: activeKey, on: true })
    }
  }, [pipeline?.active, activeKey]) // eslint-disable-line react-hooks/exhaustive-deps

  // ── Feature 7: sincronizar tag da aba com estágio do pipeline ────────────
  const PIPELINE_TAG_MAP = {
    criando_plano: 'planejando',
    implementando:  'implementando',
    testando:       'testando',
    sugerindo:      'pensando melhorias',
    melhorias:      'melhorando',
    finalizado:     'finalizado',
  }
  useEffect(() => {
    if (!pipeline?.active || !pipeline.stage || !activeKey) return
    const tag = PIPELINE_TAG_MAP[pipeline.stage]
    if (tag) api('/api/tag', { key: activeKey, tag }).catch(() => {})
  }, [pipeline?.stage, activeKey]) // eslint-disable-line react-hooks/exhaustive-deps

  // ── Pipeline: auto-avançar stages automáticos quando Claude termina ─────
  useEffect(() => {
    if (!pipeline?.awaitingAdvance || !activeKey) return
    const { stage } = pipeline
    const key = activeKey

    if (stage === 'implementando') {
      // Auto: vai para modo de teste — aguarda o usuário verificar
      dispatch({ type: 'PIPELINE_SET_STAGE', key, stage: 'testando' })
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
    // 'criando_plano', 'testando' e 'melhorias': aguardam ação do usuário
  }, [pipeline?.awaitingAdvance, pipeline?.stage]) // eslint-disable-line react-hooks/exhaustive-deps

  // ── Pipeline: funções de controle ───────────────────────────────────────
  // Feature 2: pede confirmação antes de implementar, mostrando pontos do plano
  function requestAdvanceToPipeline() {
    if (!activeKey) return
    const items = activeTab?.items || []
    const points = parseSuggestions(items)
    setPlanPoints(points.length > 0 ? points : [])
    setPlanConfirmOpen(true)
  }

  function advanceToPipeline() {
    if (!activeKey) return
    setPlanConfirmOpen(false)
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

  function activatePipeline() {
    if (!activeKey) return
    const newPipeline = {
      active: true, stage: 'criando_plano',
      suggestions: [], awaitingAdvance: false,
      summaryFirst: false, kickoffDone: false,
      startedAt: Date.now(), stagesCompleted: [], task: '',
    }
    dispatch({ type: 'PIPELINE_ACTIVATE', key: activeKey })
    dispatch({ type: 'SET_PLAN', key: activeKey, on: true })
    api('/api/plan', { key: activeKey, on: true })
    api('/api/pipeline', { key: activeKey, pipeline: newPipeline }).catch(() => {})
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
    api('/api/send', { key: activeKey, text: 'Sugira mais melhorias ou otimizações. Responda SOMENTE com uma lista numerada, sem introdução nem conclusão. Cada item deve ter título em negrito seguido de descrição detalhada:\n1. **Título da melhoria**: Descrição detalhada do que será feito e por quê.' })
  }

  function pipelineFinalize() {
    if (!activeKey) return
    dispatch({ type: 'PIPELINE_SET_STAGE', key: activeKey, stage: 'finalizado' })
    api('/api/send', { key: activeKey, text: 'Finalizado, dê commit em tudo e dê push' })
  }

  // Feature 3: reconhecer retomada de pipeline ativo
  function acknowledgeResume() {
    if (!activeKey) return
    dispatch({ type: 'PIPELINE_RESUME_ACKNOWLEDGED', key: activeKey })
  }

  function pipelineTestSuccess() {
    if (!activeKey) return
    dispatch({ type: 'PIPELINE_SET_STAGE', key: activeKey, stage: 'sugerindo' })
    api('/api/send', { key: activeKey, text: 'Sugira melhorias para este projeto. Responda SOMENTE com uma lista numerada, sem introdução nem conclusão. Cada item deve ter título em negrito seguido de descrição detalhada:\n1. **Título da melhoria**: Descrição detalhada do que será feito e por quê.' })
  }

  function pipelineRetrySuggestions() {
    if (!activeKey) return
    dispatch({ type: 'PIPELINE_SET_STAGE', key: activeKey, stage: 'sugerindo' })
    api('/api/send', { key: activeKey, text: 'Sugira melhorias para este projeto. Responda SOMENTE com uma lista numerada, sem introdução nem conclusão. Cada item deve ter título em negrito seguido de descrição detalhada:\n1. **Título da melhoria**: Descrição detalhada do que será feito e por quê.' })
  }

  function pipelineTestFailure(feedback) {
    if (!activeKey) return
    // Recupera a tarefa original (primeiro prompt do usuário na conversa)
    const items = activeTab?.items || []
    const firstUser = items.find(it => it.type === 'user')
    const originalTask = firstUser?.text || ''
    // Volta para criando_plano e reativa plan mode
    dispatch({ type: 'PIPELINE_SET_STAGE', key: activeKey, stage: 'criando_plano' })
    dispatch({ type: 'SET_PLAN', key: activeKey, on: true })
    api('/api/plan', { key: activeKey, on: true })
    const enriched = [
      'A implementação anterior não funcionou corretamente.',
      originalTask ? `\nTarefa original: ${originalTask}` : '',
      feedback ? `\nProblema encontrado: ${feedback}` : '',
      '\n\nRevise o plano e proponha uma correção.',
    ].join('')
    api('/api/send', { key: activeKey, text: enriched })
  }

  // Ctrl+V paste image
  useEffect(() => {
    async function handlePaste(e) {
      if (!activeTab) return
      const items = e.clipboardData?.items
      if (!items) return
      const images = Array.from(items).filter(it => it.type.startsWith('image/'))
      if (!images.length) return
      e.preventDefault()
      images.forEach((item) => {
        const blob = item.getAsFile()
        if (!blob) return
        const id = 'paste_' + (++pasteIdRef.current)
        const previewUrl = URL.createObjectURL(blob)
        dispatch({ type: 'ADD_STAGED_FILE', file: {
          id, name: 'colado.png', size: blob.size, type: blob.type,
          path: null, loading: true, progress: 0, previewUrl,
        } })
        const fd = new FormData()
        fd.append('file', blob, 'colado.png')
        const { promise, abort } = uploadWithProgress(
          '/api/paste?t=' + encodeURIComponent(T), fd,
          (pct) => dispatch({ type: 'UPDATE_STAGED_FILE', id, patch: { progress: pct } })
        )
        registerUpload(id, abort)
        promise
          .then((j) => {
            if (j.ok) {
              dispatch({ type: 'UPDATE_STAGED_FILE', id, patch: { name: j.name, path: j.path, loading: false, progress: 100 } })
            } else {
              dispatch({ type: 'REMOVE_STAGED_FILE', id })
              dispatch({ type: 'SET_FLASH', flash: { text: 'Erro ao colar imagem', kind: 'err' } })
            }
          })
          .catch((err) => {
            dispatch({ type: 'REMOVE_STAGED_FILE', id })
            if (!err.aborted) dispatch({ type: 'SET_FLASH', flash: { text: 'Erro ao colar imagem', kind: 'err' } })
          })
          .finally(() => { finishUpload(id) })
      })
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

  // Expõe ações com UI local (edição de URL e troca de modelo) para o menu
  // global unificado, via registro explícito (useUiActions).
  useEffect(() => register('openFrontUrlEdit', openUrlEdit), [register, weburl]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => register('openModelPicker', () => setModelPickerOpen(true)), [register])

  async function saveUrl() {
    const url = urlDraft.trim()
    if (!activeTab) return
    setEditingUrl(false)
    dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, weburl: url || null } })
    await api('/api/weburl', { key: activeKey, url })
  }

  async function switchModel(model) {
    if (!activeTab || switchingModel) return
    setSwitchingModel(true)
    setModelPickerOpen(false)
    try {
      await api('/api/switch_model', { model, key: activeKey })
      dispatch({ type: 'SET_GEMINI_MODEL', model })
    } catch (e) {
      console.error('Erro ao trocar modelo', e)
      dispatch({ type: 'SET_FLASH', flash: { text: '❌ Erro ao trocar modelo. Tente novamente.', kind: 'err', duration: 4000 } })
    } finally {
      setSwitchingModel(false)
    }
  }

  async function switchProvider() {
    if (!activeTab || switchingProvider || activeTab.busy || tabProvider === 'antigravity') return
    const provider = tabProvider === 'codex' ? 'claude' : 'codex'
    setSwitchingProvider(true)
    try {
      const res = await api('/api/provider', { key: activeKey, provider }, { timeout: 30000, noRetry: true })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.error || 'Não foi possível trocar o agente')
      dispatch({ type: 'SET_FLASH', flash: { text: `✓ Agora usando ${provider === 'codex' ? 'Codex' : 'Claude'}`, kind: 'ok', duration: 3000 } })
    } catch (e) {
      dispatch({ type: 'SET_FLASH', flash: { text: `❌ ${e.message || 'Erro ao trocar o agente'}`, kind: 'err', duration: 5000 } })
    } finally {
      setSwitchingProvider(false)
    }
  }

  // ── Swipe down para sair do focus mode ────────────────────────────────────
  const swipeTouchY = React.useRef(null)
  function onSwipeTouchStart(e) {
    if (!focusMode) return
    swipeTouchY.current = e.touches[0]?.clientY ?? null
  }
  function onSwipeTouchEnd(e) {
    if (!focusMode || swipeTouchY.current === null) return
    const dy = (e.changedTouches[0]?.clientY ?? 0) - swipeTouchY.current
    swipeTouchY.current = null
    if (dy > 60) dispatch({ type: 'TOGGLE_FOCUS_MODE' })
  }

  return (
    <div
      className={'scr' + (active ? ' on' : '')}
      id="chat"
      style={{ position: 'relative' }}
      onTouchStart={onSwipeTouchStart}
      onTouchEnd={onSwipeTouchEnd}
    >
      <PipelineKickoffPanel />
      <PromptHistoryPanel />
      {/* ── Barra de contexto (nova) ───────────────────────────────────── */}
      {!focusMode && <div
        className="flex shrink-0 items-center gap-2 px-3 py-2 text-sm"
        style={{ borderBottom: '1px solid rgb(39 39 42)', background: 'rgb(9 9 11)', minHeight: 38 }}
      >
        {editingUrl ? (
          <div className="url-edit-row" style={{ flex: 1, display: 'flex', gap: 6 }}>
            <input
              ref={urlInputRef}
              className="txt"
              placeholder="http://100.x.x.x:5173"
              value={urlDraft}
              onChange={e => setUrlDraft(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') saveUrl(); if (e.key === 'Escape') setEditingUrl(false) }}
              style={{ flex: 1 }}
            />
            <button onClick={saveUrl} style={{ background: 'var(--green)', padding: '2px 8px', borderRadius: 6, fontSize: 13 }}>✓</button>
            <button onClick={() => setEditingUrl(false)} style={{ background: 'var(--gray)', padding: '2px 8px', borderRadius: 6, fontSize: 13 }}>✕</button>
          </div>
        ) : (
          <>
            {/* Dot de grupo */}
            {(() => {
              const { tabGroupAssign = {}, tabGroups = {} } = state
              const activeGroup = tabGroupAssign?.[activeKey] && tabGroups?.[tabGroupAssign[activeKey]]
              return activeGroup ? (
                <span
                  style={{ width: 8, height: 8, borderRadius: '50%', background: activeGroup.color, flexShrink: 0, display: 'inline-block' }}
                  title={`Grupo: ${activeGroup.name}`}
                />
              ) : null
            })()}

            {/* Título do projeto */}
            <span className="font-medium text-zinc-100 truncate" style={{ maxWidth: 160 }}>{title}</span>

            {/* Separador */}
            <span className="text-zinc-700 shrink-0">/</span>

            {/* Portas ativas — clique abre PortOpenModal */}
            {activeTab?.ports && activeTab.ports.length > 0 && activeTab.ports.map(p => (
              <button
                key={p}
                onClick={() => setOpenPort(p)}
                className="font-mono text-xs text-zinc-500 shrink-0 hover:text-zinc-300 transition-colors focus:outline-none"
                style={{ background: 'transparent', border: 'none', cursor: 'pointer', padding: 0 }}
                title={`Abrir :${p}`}
              >
                :{p}
              </button>
            ))}

            {/* Botão + adicionar porta */}
            <button
              onClick={() => setAddPortOpen(true)}
              title="Adicionar / gerenciar portas"
              className="shrink-0 text-zinc-600 hover:text-zinc-400 transition-colors focus:outline-none"
              style={{ background: 'transparent', border: 'none', cursor: 'pointer', fontSize: 15, padding: '0 2px', lineHeight: 1, display: 'flex', alignItems: 'center' }}
            >
              +
            </button>

            {/* Port alert: portas recém detectadas na conversa */}
            {state.portSuggestions && state.portSuggestions[activeKey]?.length > 0 && (() => {
              const ports = state.portSuggestions[activeKey]
              return ports.map(p => (
                <button
                  key={p}
                  onClick={() => setOpenPort(p)}
                  className="flex items-center gap-1 rounded-md font-mono text-xs shrink-0 transition-colors focus:outline-none"
                  style={{ background: 'rgb(5 46 22)', color: 'rgb(52 211 153)', padding: '2px 8px', border: 'none', cursor: 'pointer' }}
                  title={`Abrir :${p}`}
                >
                  <Zap size={11} />
                  :{p} detectada
                </button>
              ))
            })()}

            {/* Modal de porta (inline, sem a barra de gerenciamento) */}
            {openPort && (
              <PortOpenModal
                port={openPort}
                tsIp={state.tsIp}
                lanIp={state.lanIp}
                onClose={() => setOpenPort(null)}
              />
            )}

            {/* Badge do modo (Plan/Auto) */}
            <button
              className="mode-chip shrink-0"
              onClick={() => setModeOpen(true)}
              title={withShortcut('Modo de permissão / Plan', 'togglePlan')}
              style={{ marginLeft: 'auto', fontSize: 11 }}
            >
              {planOn ? '📋 Plan' : autoLevel === 'tudo' ? '⚡ Auto' : autoLevel === 'edicoes' ? '✏️ Edições' : '🔒'}
            </button>

            {/* Indicadores de conexão SSE */}
            {sseDisconnected && (
              <span className="sse-offline-badge shrink-0" title="Sem conexão com o servidor" style={{ fontSize: 11 }}>
                ⚠ offline
              </span>
            )}
            {networkSlow && !sseDisconnected && (
              <span className="sse-slow-badge shrink-0" style={{ fontSize: 11 }}>🐌</span>
            )}

            {/* Stop */}
            {activeTab?.busy && (
              <button
                onClick={interrupt}
                title={withShortcut('Interromper', 'interrupt')}
                className="shrink-0 flex items-center justify-center rounded-md text-amber-400 hover:text-amber-300 transition-colors focus:outline-none"
                style={{ background: 'transparent', border: 'none', cursor: 'pointer', padding: '3px 6px' }}
              >
                <Square size={14} fill="currentColor" />
              </button>
            )}

            {/* Badge de modelo */}
            {tabProvider === 'antigravity' ? (
              <button
                onClick={() => setModelPickerOpen(true)}
                title={`Gemini — toque para trocar modelo\nAtual: ${geminiModel}`}
                className="shrink-0 rounded-md border border-zinc-800 text-xs text-zinc-400 hover:border-zinc-700 hover:text-zinc-200 transition-colors focus:outline-none"
                style={{ background: 'transparent', cursor: 'pointer', padding: '2px 8px', whiteSpace: 'nowrap', opacity: switchingModel ? 0.6 : 1 }}
              >
                {switchingModel ? '⟳' : '✦'} {geminiModel?.replace('gemini-', 'G').replace(/-/g, ' ')}
              </button>
            ) : (
              <button
                onClick={switchProvider}
                disabled={switchingProvider || !!activeTab?.busy}
                title={`Usando ${tabProvider === 'codex' ? 'Codex' : 'Claude'} — toque para alternar`}
                className="shrink-0 rounded-md border border-zinc-800 text-xs text-zinc-400 hover:border-zinc-700 hover:text-zinc-200 transition-colors focus:outline-none"
                style={{ background: 'transparent', cursor: activeTab?.busy ? 'not-allowed' : 'pointer', padding: '2px 8px', whiteSpace: 'nowrap', opacity: switchingProvider ? 0.6 : 1 }}
              >
                {switchingProvider ? '⟳ Trocando' : tabProvider === 'codex' ? '◉ Codex' : '◆ Claude'}
              </button>
            )}

            {/* Browser por aba */}
            <button
              className="mode-chip shrink-0"
              onClick={() => activeKey && dispatch({ type: 'BROWSER_TOGGLE', key: activeKey })}
              title={activeTab?.browserOpen ? 'Fechar browser' : 'Abrir browser'}
              style={{
                fontSize: '13px', padding: '2px 7px',
                opacity: activeTab?.browserOpen ? 1 : 0.7,
                background: activeTab?.browserOpen ? 'rgba(52,211,153,0.12)' : undefined,
                color: activeTab?.browserOpen ? 'rgb(52 211 153)' : undefined,
              }}
            >
              🌐
            </button>

            {/* Mais opções ⋯ */}
            <button
              className="mode-chip shrink-0"
              onClick={() => setMoreOpen(true)}
              title="Mais opções"
              style={{ fontSize: '16px', padding: '2px 8px' }}
            >
              ⋯
            </button>
          </>
        )}
      </div>}

      {/* ── Sheet de gerenciamento de portas ───────────────────────────── */}
      {addPortOpen && (
        <div className="menu-overlay" onClick={() => setAddPortOpen(false)}>
          <div className="menu-sheet" onClick={e => e.stopPropagation()}>
            <div className="menu-handle" />
            <div className="menu-section-title">Gerenciar portas</div>
            <div style={{ padding: '0 4px 8px' }}>
              <ProjectPortsBar />
            </div>
          </div>
        </div>
      )}

      {/* ── Mini-sheet de Modo (Plan / Auto) ───────────────────────────── */}
      {modeOpen && (
        <div className="menu-overlay" onClick={() => setModeOpen(false)}>
          <div className="menu-sheet" onClick={e => e.stopPropagation()} {...modeSwipe}>
            <div className="menu-handle" />
            <div className="menu-section-title">Plan</div>
            <button
              className="menu-item"
              onClick={() => { togglePlan(); setModeOpen(false) }}
              title={withShortcut('Plan mode', 'togglePlan')}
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

      {/* ── Bottom-sheet "Mais opções" (⋯) ─────────────────────────────── */}
      {moreOpen && (() => {
        const cost = (usageData?.tab_usd || {})[activeKey]
        const canRepeat = !activeTab?.busy && (activeTab?.items || []).some(it => it.type === 'user')
        return (
          <div className="menu-overlay" onClick={() => setMoreOpen(false)}>
            <div className="menu-sheet" onClick={e => e.stopPropagation()} {...moreSwipe}>
              <div className="menu-handle" />

              {/* Custo da aba (info) */}
              {cost > 0 && (
                <div style={{ padding: '4px 16px 8px', display: 'flex', alignItems: 'center', gap: 6 }}>
                  <span className="chat-cost-badge" title="Custo acumulado desta aba">{formatCost(cost)}</span>
                  <span style={{ fontSize: '12px', color: 'var(--muted)' }}>custo desta aba</span>
                </div>
              )}

              <button
                className="menu-item"
                onClick={() => { setMoreOpen(false); dispatch({ type: 'SET_SCREEN', screen: 'session_history' }) }}
              >
                📚 Histórico de sessões
              </button>

              {weburl && (
                <a
                  className="menu-item"
                  href={weburl}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={() => setMoreOpen(false)}
                  style={{ textDecoration: 'none', color: 'inherit', display: 'flex', alignItems: 'center', gap: 8 }}
                >
                  🌐 Abrir site do projeto
                </a>
              )}

              <button
                className="menu-item"
                onClick={() => { setMoreOpen(false); setPromptsOpen(true) }}
                disabled={userPrompts.length === 0}
                style={{ opacity: userPrompts.length === 0 ? 0.4 : 1 }}
              >
                📝 Meus prompts{userPrompts.length > 0 ? ` (${userPrompts.length})` : ''}
              </button>

              {canRepeat && (
                <button
                  className="menu-item"
                  onClick={() => { setMoreOpen(false); repeatLastTask() }}
                >
                  ↩ Repetir última tarefa
                </button>
              )}

              <button
                className="menu-item"
                onClick={() => { setMoreOpen(false); hasTemplate ? clearTemplate() : saveTemplate() }}
              >
                {hasTemplate ? '⭐ Remover template desta aba' : '☆ Salvar último prompt como template'}
              </button>

              <button
                className="menu-item"
                onClick={() => { setMoreOpen(false); dispatch({ type: 'TOGGLE_FOCUS_MODE' }) }}
              >
                🔭 {focusMode ? 'Desativar focus mode' : 'Ativar focus mode (oculta abas)'}
              </button>

              {activeKey && (activeTab?.items || []).length > 0 && (
                <a
                  className="menu-item"
                  href={`/api/sessions/export?key=${encodeURIComponent(activeKey)}&t=${encodeURIComponent(T)}`}
                  download
                  onClick={() => setMoreOpen(false)}
                  style={{ textDecoration: 'none', color: 'inherit', display: 'flex', alignItems: 'center', gap: 8 }}
                >
                  💾 Exportar conversa (.md)
                </a>
              )}
            </div>
          </div>
        )
      })()}

      {/* ── Painel "Meus prompts" (lista/pesquisa da conversa atual) ────── */}
      {promptsOpen && (
        <PromptJumpPanel
          prompts={userPrompts}
          onJump={(pos) => logRef.current?.jumpToUserMsg(pos)}
          onClose={() => setPromptsOpen(false)}
        />
      )}

      {/* Menu unificado (☰) agora vive em GlobalMenu.jsx — inclui as ações da aba. */}

      {/* ── Feature 2: Confirmação antes de implementar ──────────────────── */}
      {planConfirmOpen && (
        <div className="menu-overlay" onClick={() => setPlanConfirmOpen(false)}>
          <div className="menu-sheet" onClick={e => e.stopPropagation()}>
            <div className="menu-handle" />
            <div className="menu-section-title" style={{ textAlign: 'center', fontSize: '14px' }}>
              ⚙️ Confirmar implementação
            </div>
            {planPoints.length > 0 ? (
              <div style={{ padding: '8px 16px 4px', display: 'flex', flexDirection: 'column', gap: '6px' }}>
                <div style={{ fontSize: '12px', color: 'var(--muted)', marginBottom: '4px' }}>
                  Pontos do plano detectados:
                </div>
                {planPoints.slice(0, 8).map((p, i) => (
                  <div key={i} style={{
                    fontSize: '12px', color: 'var(--fg)',
                    padding: '6px 10px', background: 'rgba(255,255,255,0.05)',
                    borderRadius: '6px', borderLeft: '3px solid #7c3aed',
                    lineHeight: 1.4,
                  }}>
                    {p.text}
                  </div>
                ))}
              </div>
            ) : (
              <div style={{ padding: '8px 16px', fontSize: '12px', color: 'var(--muted)' }}>
                O Claude vai implementar o plano acima.
              </div>
            )}
            <div style={{ padding: '12px 16px', display: 'flex', gap: '8px' }}>
              <button
                className="menu-item"
                onClick={() => setPlanConfirmOpen(false)}
                style={{ flex: 1, textAlign: 'center', justifyContent: 'center' }}
              >← Revisar plano</button>
              <button
                onClick={advanceToPipeline}
                style={{
                  flex: 1, padding: '12px 0', borderRadius: '10px',
                  background: '#14532d', color: '#4ade80',
                  border: '1px solid #16a34a', cursor: 'pointer',
                  fontWeight: 700, fontSize: '13px', textAlign: 'center',
                }}
              >✅ Implementar agora</button>
            </div>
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

      {/* Feature 3: banner de retomada de pipeline restaurado */}
      {pipeline?.active && pipeline._restored && (
        <div style={{
          background: '#1e1b4b', borderBottom: '2px solid #6d28d9',
          padding: '10px 16px', display: 'flex', alignItems: 'center', gap: '10px',
          flexShrink: 0,
        }}>
          <span style={{ fontSize: '16px' }}>🔄</span>
          <div style={{ flex: 1, fontSize: '12px', color: '#c4b5fd', lineHeight: 1.4 }}>
            <strong>Pipeline ativo restaurado</strong> — etapa: <em>{pipeline.stage?.replace('_', ' ')}</em>
            {pipeline.task ? ` · "${pipeline.task.slice(0, 50)}${pipeline.task.length > 50 ? '…' : ''}"` : ''}
          </div>
          <button onClick={acknowledgeResume} style={{
            fontSize: '11px', padding: '4px 10px', borderRadius: '6px',
            background: '#4c1d95', color: '#ddd6fe',
            border: '1px solid #6d28d9', cursor: 'pointer', whiteSpace: 'nowrap',
          }}>✓ Ok, continuar</button>
          <button onClick={exitPipeline} style={{
            fontSize: '11px', padding: '4px 10px', borderRadius: '6px',
            background: 'rgba(255,255,255,0.06)', color: 'rgba(255,255,255,0.4)',
            border: '1px solid rgba(255,255,255,0.12)', cursor: 'pointer',
          }}>✕</button>
        </div>
      )}

      <PipelineStatusBar onAdvance={advanceToPipeline} onAdvanceRequest={requestAdvanceToPipeline} onExit={exitPipeline} onActivate={activatePipeline} />
      {(() => {
        const _items = activeTab?.items || []
        const _hasUser = _items.some(it => it.type === 'user')
        const _hint = activeTab?.firstMessage
        return !_hasUser && _hint ? (
          <div className="first-msg-hint" role="button" tabIndex={0}
            onClick={() => dispatch({ type: 'SET_SCREEN', screen: 'prompt_history' })}
            onKeyDown={e => e.key === 'Enter' && dispatch({ type: 'SET_SCREEN', screen: 'prompt_history' })}
            title="Ver histórico de prompts desta conversa"
          >
            <span>💬 Esta conversa começou com:</span>
            <em>&quot;{_hint}&quot;</em>
            <span style={{ fontSize: '0.7rem', opacity: 0.5, marginTop: 2 }}>toque para ver histórico →</span>
          </div>
        ) : null
      })()}
      <MessageLog ref={logRef} />
      <BrowserPanel />
      <PermissionPanel />
      <TestModePanel onSuccess={pipelineTestSuccess} onFailure={pipelineTestFailure} />
      {!focusMode && <SuggestionsPanel
        onImplement={pipelineImplementSelected}
        onNextRound={pipelineNextRound}
        onFinalize={pipelineFinalize}
        onRetry={pipelineRetrySuggestions}
      />}
      <QuickPromptsBar />
      <StagedFileChip />
      <InputBar />
      <FilePreviewModal />

      {/* ── Status bar (rodapé) ────────────────────────────────────────── */}
      {!focusMode && (() => {
        const sessionCost = (usageData?.tab_usd || {})[activeKey] || 0
        return (
          <div
            className="flex shrink-0 items-center gap-4 px-4 py-1 text-xs text-zinc-600"
            style={{ borderTop: '1px solid rgb(39 39 42)', background: 'rgb(9 9 11)' }}
          >
            <span className="flex items-center gap-1.5">
              <span
                style={{
                  width: 6, height: 6, borderRadius: '50%', flexShrink: 0, display: 'inline-block',
                  background: sseDisconnected ? 'rgb(248 113 113)' : 'rgb(52 211 153)',
                }}
              />
              {sseDisconnected ? 'desconectado' : 'conectado'}
            </span>
            {sessionCost > 0 && (
              <span>sessão {formatCost(sessionCost)}</span>
            )}
            {activeTab?.items?.length > 0 && (
              <span>{activeTab.items.length} msgs</span>
            )}
            <div style={{ flex: 1 }} />
            <span>ctrl+k comandos</span>
          </div>
        )
      })()}
    </div>
  )
}
