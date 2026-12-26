import ExecTabBanner from '../obrain/ExecTabBanner'
import { BrainSendHost, BrainSendButton, BrainSendSelection } from '../obrain/BrainSend'
import { openBrainSend } from '../obrain/brainSendStore'
import useDefaultModel, { saveDefaultModel, refreshModelCatalog } from '../../hooks/useDefaultModel'
import ModelCatalogBar from '../chat/ModelCatalogBar'
import React, { useEffect, useState, useRef } from 'react'
import { createPortal } from 'react-dom'
import { headerLevel } from '../../utils/headerLevel'
import {
  Zap, Square, PanelLeft, Plus, ChevronDown,
  ChevronRight, ChevronLeft, Check, Trash2, History, FileText,
  Star, Download, Globe, Telescope, Cpu,
} from 'lucide-react'
import useNav from '../../hooks/useNav'
import useTabActions from '../../hooks/useTabActions'
import useTabBarHidden from '../../hooks/useTabBarHidden'

// Cor do dot de status da aba ativa (espelha resolveTabDot da TabBar).
function activeDotColor(tb, tag) {
  if (tb?.busy) return '#34d399'          // emerald — ocupada
  if (tb?.permId) return '#fbbf24'        // amber — permissão pendente
  if (tag === 'finalizado') return '#22c55e'
  if (tag) return '#fbbf24'
  return 'var(--z600)'                        // zinc — ociosa
}
import { useNetworkQuality } from '../../hooks/useNetworkQuality'
import { useWakeLock } from '../../hooks/useWakeLock'
import { useBusyNotification } from '../../hooks/useBusyNotification'
import { useApp } from '../../context/AppContext'
import { api, apiFetch, T, formatCost } from '../../api'
import { deriveModelHeader, modelNameFor as modelNameForUtil, modelRowInfo } from '../../utils/model'
import MessageLog from '../chat/MessageLog'
import PermissionPanel from '../chat/PermissionPanel'
import BgTasksBar from '../chat/BgTasksBar'
import ModelUnavailableCard from '../chat/ModelUnavailableCard'
import MissingFolderCard from '../chat/MissingFolderCard'
import QuickPromptsBar from '../chat/QuickPromptsBar'
import StagedFileChip from '../chat/StagedFileChip'
import InputBar from '../chat/InputBar'
import RunStatusStrip from '../chat/RunStatusStrip'
import ExecHealthPanel from '../chat/ExecHealthPanel'
import useSwipeClose from '../../hooks/useSwipeClose'
import { withShortcut } from '../../hooks/shortcuts'
import { PortOpenModal } from '../chat/ProjectPortsBar'
import ProjectPortsBar from '../chat/ProjectPortsBar'
import PortEditSheet from '../chat/PortEditSheet'
import { Pencil, Paperclip } from 'lucide-react'
import PromptHistoryPanel from '../chat/PromptHistoryPanel'
import { PIPELINE_ENABLED } from '../../config/flags'
import FilePreviewModal from '../chat/FilePreviewModal'

import PipelineStatusBar from '../chat/PipelineStatusBar'
import SuggestionsPanel from '../chat/SuggestionsPanel'
import TestModePanel from '../chat/TestModePanel'
import PipelineKickoffPanel from '../chat/PipelineKickoffPanel'
import PromptJumpPanel from '../chat/PromptJumpPanel'
import BrowserPanel from '../BrowserPanel'
import { obrainSet } from '../obrain/obrainStore'
import { parseSuggestions } from '../../utils/parseSuggestions'
import { uploadWithProgress, registerUpload, finishUpload } from '../../utils/uploads'
import useChatActions from '../../hooks/useChatActions'
import { useUiActions } from '../../context/UiActionsContext'
import Icon from '../Icon'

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
  const { newTab, pending, done } = useNav()
  const tabBarHidden = useTabBarHidden()
  const { activeKey, tabs, tabOrder = [], tabTags = {}, autoLevel, backend, geminiModel, usageData, sseDisconnected, focusMode } = state
  // Rename inline do título (toque longo) e dropdown rápido de abas (#9).
  const [editingTitle, setEditingTitle] = useState(false)
  const [titleDraft, setTitleDraft] = useState('')
  const titleInputRef = useRef(null)
  const longPressRef = useRef(null)
  const tabJumpBtnRef = useRef(null)
  const [tabJumpOpen, setTabJumpOpen] = useState(false)
  const [editingUrl, setEditingUrl] = useState(false)
  const [urlDraft, setUrlDraft] = useState('')
  const [openPort, setOpenPort] = useState(null)   // porta do PortOpenModal (inline)
  const [editPort, setEditPort] = useState(null)   // porta sendo editada (PortEditSheet)
  const portLongPressRef = useRef(null)            // controle de toque longo no chip de porta
  const [addPortOpen, setAddPortOpen] = useState(false)
  const [modeOpen, setModeOpen] = useState(false)
  const [planConfirmOpen, setPlanConfirmOpen] = useState(false)
  const [planPoints, setPlanPoints] = useState([])
  const modeSwipe = useSwipeClose(() => setModeOpen(false))
  const [moreOpen, setMoreOpen] = useState(false)
  // Largura real da barra do header -> nível de compactação (nome sempre visível)
  const hdrRef = useRef(null)
  const [hdrLevel, setHdrLevel] = useState(0)
  useEffect(() => {
    const el = hdrRef.current
    if (!el) return undefined
    const apply = () => setHdrLevel(headerLevel(el.clientWidth))
    apply()
    if (typeof ResizeObserver === 'undefined') { window.addEventListener('resize', apply); return () => window.removeEventListener('resize', apply) }
    const ro = new ResizeObserver(apply)
    ro.observe(el)
    return () => ro.disconnect()
  }, [focusMode])
  const [moreView, setMoreView] = useState('main')   // 'main' | 'model'
  const moreSwipe = useSwipeClose(() => { setMoreOpen(false); setMoreView('main') })
  const [claudeModels, setClaudeModels] = useState(null)
  const [loadingModels, setLoadingModels] = useState(false)
  const [refreshingModels, setRefreshingModels] = useState(false)
  const [switchingTabModel, setSwitchingTabModel] = useState(false)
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

  // ── Rename inline do título na barra de contexto (toque longo) ───────────
  function startTitleRename() {
    if (!activeKey || !activeTab) return
    setTitleDraft(activeTab.name || '')
    setEditingTitle(true)
    setTimeout(() => titleInputRef.current?.select(), 50)
  }
  function commitTitleRename() {
    const label = (titleDraft || '').trim().slice(0, 60)
    if (activeKey && label) api('/api/rename', { key: activeKey, label, remember: false }).catch(() => {})
    setEditingTitle(false)
  }
  function onTitlePressStart() {
    clearTimeout(longPressRef.current)
    longPressRef.current = setTimeout(startTitleRename, 550)
  }
  function onTitlePressEnd() { clearTimeout(longPressRef.current) }

  // ── Trocar de aba (anterior/próxima) — usado pelo swipe no chat (#3) ─────
  function cycleTab(dir) {
    if (!tabOrder.length) return
    const idx = tabOrder.indexOf(activeKey)
    if (idx === -1) return
    const next = tabOrder[(idx + dir + tabOrder.length) % tabOrder.length]
    if (next && next !== activeKey) dispatch({ type: 'SWITCH_TAB', key: next })
  }

  // ── Gestos de swipe no chat: borda esquerda abre sidebar (#2); ───────────
  //    swipe horizontal troca de aba (#3). Só no mobile e com a barra oculta.
  const swipeStart = useRef(null)
  function onChatTouchStart(e) {
    if (e.touches?.length !== 1) { swipeStart.current = null; return }
    const t = e.touches[0]
    swipeStart.current = { x: t.clientX, y: t.clientY }
  }
  function onChatTouchEnd(e) {
    const s = swipeStart.current; swipeStart.current = null
    if (!s || !tabBarHidden || window.innerWidth >= 900) return
    const t = e.changedTouches?.[0]; if (!t) return
    const dx = t.clientX - s.x, dy = t.clientY - s.y
    if (Math.abs(dx) < 60 || Math.abs(dx) < Math.abs(dy) * 2) return  // não é horizontal
    if (s.x < 28 && dx > 0) { dispatch({ type: 'SIDEBAR_TOGGLE' }); return }  // borda esquerda → abre
    cycleTab(dx < 0 ? 1 : -1)  // ← próxima / → anterior
  }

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
    dispatch({ type: 'SET_FLASH', flash: { text: 'Template salvo para esta aba', kind: 'ok' } })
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
  const { register, invoke } = useUiActions()
  const { closeTab } = useTabActions()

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
      // Qualquer arquivo colado (imagem OU outros tipos vindos do Windows). (#6)
      const files = Array.from(items)
        .filter(it => it.kind === 'file')
        .map(it => it.getAsFile())
        .filter(Boolean)
      if (!files.length) return
      e.preventDefault()
      files.forEach((blob) => {
        const isImg = (blob.type || '').startsWith('image/')
        const name = blob.name || (isImg ? 'colado.png' : 'colado.bin')
        const id = 'paste_' + (++pasteIdRef.current)
        const previewUrl = isImg ? URL.createObjectURL(blob) : null
        dispatch({ type: 'ADD_STAGED_FILE', file: {
          id, name, size: blob.size, type: blob.type,
          path: null, loading: true, progress: 0, previewUrl, mode: 'file',
        } })
        const fd = new FormData()
        fd.append('file', blob, name)
        // Imagem → /api/paste (trata HEIC etc.); outros → /api/upload.
        const endpoint = isImg
          ? '/api/paste?t=' + encodeURIComponent(T)
          : '/api/upload?t=' + encodeURIComponent(T)
        const { promise, abort } = uploadWithProgress(
          endpoint, fd,
          (pct) => dispatch({ type: 'UPDATE_STAGED_FILE', id, patch: { progress: pct } })
        )
        registerUpload(id, abort)
        promise
          .then((j) => {
            if (j.ok) {
              dispatch({ type: 'UPDATE_STAGED_FILE', id, patch: { name: j.name, path: j.path, loading: false, progress: 100 } })
            } else {
              dispatch({ type: 'UPDATE_STAGED_FILE', id, patch: { loading: false, failed: true, error: j.error || 'erro' } })
              dispatch({ type: 'SET_FLASH', flash: { text: j.error || 'Erro ao colar arquivo', kind: 'err', duration: 5000 } })
            }
          })
          .catch((err) => {
            if (err.aborted) { dispatch({ type: 'REMOVE_STAGED_FILE', id }); return }
            dispatch({ type: 'UPDATE_STAGED_FILE', id, patch: { loading: false, failed: true, error: 'falha de rede' } })
            dispatch({ type: 'SET_FLASH', flash: { text: 'Erro ao colar arquivo', kind: 'err' } })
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
  // P55: o modelo no estado vazio abre o seletor certo do provider da aba
  useEffect(() => register('openModelMenu', () => {
    if (tabProvider === 'antigravity') setModelPickerOpen(true)
    else if (tabProvider === 'claude') { setMoreOpen(true); setMoreView('model'); loadClaudeModels() }
  }), [register, tabProvider]) // eslint-disable-line react-hooks/exhaustive-deps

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
      dispatch({ type: 'SET_FLASH', flash: { text: 'Erro ao trocar modelo. Tente novamente.', kind: 'err', duration: 4000 } })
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
      dispatch({ type: 'SET_FLASH', flash: { text: `Agora usando ${provider === 'codex' ? 'Codex' : 'Claude'}`, kind: 'ok', duration: 3000 } })
    } catch (e) {
      dispatch({ type: 'SET_FLASH', flash: { text: `${e.message || 'Erro ao trocar o agente'}`, kind: 'err', duration: 5000 } })
    } finally {
      setSwitchingProvider(false)
    }
  }

  // ── Modelo do Claude por aba (lista vem de /api/models) ───────────────────
  const claudeModelList = claudeModels?.claude?.models || []
  // Modelo padrão das abas novas (por usuário, no banco) — única regra, sem "último escolhido"
  const { defaultModel: defaultModelId } = useDefaultModel()
  async function setAsDefaultModel(id, name) {
    const r = await saveDefaultModel(id)
    dispatch({ type: 'SET_FLASH', flash: r.ok
      ? { text: `${name || id} é o modelo padrão das abas novas`, kind: 'ok', duration: 3500 }
      : { text: `${r.error}`, kind: 'err', duration: 5000 } })
  }
  // Lógica pura centralizada em utils/model.js (testável sem React). (#4/#9)
  const modelNameFor = (id) => modelNameForUtil(id, claudeModelList)
  const { selectedModelId, actualModelId, isAutoModel, actualConfirmed, currentModelId, currentModelName, modelMismatch } =
    deriveModelHeader(activeTab, state.claudeModel, tabProvider, claudeModelList)
  const modelTooltip = (tabProvider === 'claude')
    ? `Claude${isAutoModel ? ' (Auto)' : ''}\nEm uso: ${actualModelId || selectedModelId || '—'}`
      + (actualModelId && !actualConfirmed ? ' (último conhecido — confirma na próxima mensagem)' : '')
      + (modelMismatch ? `\nSelecionado: ${activeTab.model}` : '')
      + `\n(toque para alternar provedor)`
    : ''

  async function toggleAvoidBg() {
    if (!activeKey) return
    const next = !activeTab?.avoidBg
    try {
      const res = await api('/api/tab_avoid_bg', { key: activeKey, value: next }, { timeout: 30000, noRetry: true })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.error || 'Não foi possível alterar')
      dispatch({ type: 'SET_FLASH', flash: { text: next ? 'O Claude vai rodar comandos em primeiro plano' : 'O Claude pode usar tarefas em segundo plano', kind: 'ok', duration: 3500 } })
    } catch (e) {
      dispatch({ type: 'SET_FLASH', flash: { text: `${e.message}`, kind: 'err', duration: 5000 } })
    }
  }

  // P10.1.30: "Atualizar modelos" — o servidor consulta o Claude Code agora (sem gastar inferência).
  async function refreshCatalog() {
    if (refreshingModels) return
    setRefreshingModels(true)
    const r = await refreshModelCatalog()
    if (r.ok && r.data) setClaudeModels(r.data)
    setRefreshingModels(false)
    const err = r.data?.claude?.catalog?.error
    dispatch({ type: 'SET_FLASH', flash: !r.ok || err
      ? { text: 'Não foi possível consultar o Claude Code agora; mantida a última lista.', kind: 'warn', duration: 4500 }
      : { text: 'Lista de modelos atualizada', kind: 'ok', duration: 2500 } })
  }

  function loadClaudeModels() {
    if (loadingModels) return        // sempre rebusca ao abrir: traz o que a última consulta descobriu
    setLoadingModels(true)
    apiFetch('/api/models')
      .then(r => r.json())
      .then(d => { setClaudeModels(d); setLoadingModels(false) })
      .catch(() => setLoadingModels(false))
  }

  async function pickClaudeModel(model, opts = {}) {
    if (!activeKey || switchingTabModel) return
    const resend = opts.resend ?? !!(activeTab?.modelUnavailable?.can_resend)
    const niceName = (claudeModelList.find(m => m.id === model)?.name) || model
    setSwitchingTabModel(true)
    try {
      const res = await api('/api/tab_model', opts.custom ? { model, key: activeKey, resend, custom: true } : { model, key: activeKey, resend }, { timeout: 30000, noRetry: true })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.error || 'Não foi possível trocar o modelo')
      dispatch({ type: 'SET_TAB_MODEL', key: activeKey, model })
      const extra = data.deferred ? ' — será usado a partir da próxima mensagem' : (data.resent ? ' — última mensagem reenviada' : '')
      if (data.unknown) {
        dispatch({ type: 'SET_FLASH', flash: { text: `${niceName} não está na lista da sua conta — se não houver acesso, a sessão usará outro modelo`, kind: 'warn', duration: 6000 } })
      } else {
        dispatch({ type: 'SET_FLASH', flash: { text: `Modelo alterado para ${niceName}${extra}`, kind: 'ok', duration: data.deferred ? 4500 : 3000 } })
      }
      if (opts.custom) { setClaudeModels(null); loadClaudeModels() }
      setMoreOpen(false); setMoreView('main')
    } catch (e) {
      dispatch({ type: 'SET_FLASH', flash: { text: `${e.message || 'Erro ao trocar o modelo'}`, kind: 'err', duration: 5000 } })
    } finally {
      setSwitchingTabModel(false)
    }
  }

  // ── Fechar a aba pelo menu (reusa closeTab de useTabActions) ──────────────
  async function handleCloseTabFromMenu() {
    if (!activeKey || !activeTab) return
    const key = activeKey
    setMoreOpen(false); setMoreView('main')
    if (activeTab.busy) {
      const ok = await invoke('confirm', {
        title: 'Esta aba está executando uma tarefa.',
        message: 'Fechar vai interrompê-la. Fechar mesmo assim?',
        confirmLabel: 'Fechar aba',
        cancelLabel: 'Cancelar',
        danger: true,
      })
      if (!ok) return
      closeTab(key, { skipConfirm: true })
      return
    }
    // Aba ociosa: fecha direto; closeTab já mostra o aviso "Aba fechada. Desfazer".
    closeTab(key, { skipConfirm: true })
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
      {PIPELINE_ENABLED && <PipelineKickoffPanel />}
      <PromptHistoryPanel />
      {activeKey && <ExecTabBanner tabKey={activeKey} />}
      <BrainSendHost />
      {activeKey && <BrainSendSelection tabKey={activeKey} />}
      {/* ── Barra de contexto (nova) ───────────────────────────────────── */}
      {!focusMode && <div
        ref={hdrRef}
        className="chat-context-bar flex shrink-0 items-center gap-2 py-2 text-sm"
        style={{
          borderBottom: '1px solid var(--z800)', background: 'var(--z950)', minHeight: 38,
          minWidth: 0, overflow: 'hidden',
          paddingLeft: 'max(12px, env(safe-area-inset-left))',
          paddingRight: 'max(12px, env(safe-area-inset-right))',
        }}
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
            <button onClick={saveUrl} style={{ background: 'var(--green)', padding: '2px 8px', borderRadius: 6, fontSize: 13 }}><Icon name="check" /></button>
            <button onClick={() => setEditingUrl(false)} style={{ background: 'var(--gray)', padding: '2px 8px', borderRadius: 6, fontSize: 13 }}><Icon name="x" /></button>
          </div>
        ) : (
          <>
            {/* Botão de sidebar (com badge de alertas) — só quando a barra de abas está oculta */}
            {tabBarHidden && (
              <button
                onClick={() => window.innerWidth < 900
                  ? dispatch({ type: 'SIDEBAR_TOGGLE' })
                  : dispatch({ type: 'SET_SIDEBAR' })}
                title={pending ? `${pending} aba(s) pedindo permissão` : done ? `${done} aba(s) prontas` : 'Abrir barra lateral (abas)'}
                className="shrink-0 text-zinc-400 hover:text-zinc-100 transition-colors focus:outline-none"
                style={{ background: 'transparent', border: 'none', cursor: 'pointer', padding: '2px', display: 'flex', alignItems: 'center', position: 'relative' }}
              >
                <PanelLeft size={16} />
                {(pending || done) > 0 && (
                  <span style={{
                    position: 'absolute', top: -2, right: -2, width: 8, height: 8, borderRadius: '50%',
                    background: pending ? '#fbbf24' : '#34d399', boxShadow: '0 0 0 1.5px var(--z950)',
                  }} />
                )}
              </button>
            )}

            {/* Dot de status da aba ativa (#6) */}
            {activeTab && (
              <span
                title={activeTab.busy ? 'Ocupada' : tabTags[activeKey] ? tabTags[activeKey] : 'Ociosa'}
                style={{ width: 8, height: 8, borderRadius: '50%', background: activeDotColor(activeTab, tabTags[activeKey]), flexShrink: 0, display: 'inline-block' }}
              />
            )}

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

            {/* Título do projeto — toque longo renomeia (#5) */}
            {editingTitle ? (
              <input
                ref={titleInputRef}
                className="txt"
                value={titleDraft}
                onChange={e => setTitleDraft(e.target.value)}
                onBlur={commitTitleRename}
                onKeyDown={e => { if (e.key === 'Enter') commitTitleRename(); if (e.key === 'Escape') setEditingTitle(false) }}
                style={{ maxWidth: 160, fontSize: 14, padding: '1px 6px' }}
              />
            ) : (
              <span
                className="font-medium text-zinc-100 truncate"
                data-testid="hdr-title"
                style={{ flex: '1 1 auto', minWidth: 0, maxWidth: hdrLevel === 0 ? 220 : 'none', cursor: 'pointer', userSelect: 'none' }}
                title={title + '\nToque longo / duplo-clique para renomear'}
                onDoubleClick={startTitleRename}
                onMouseDown={onTitlePressStart}
                onMouseUp={onTitlePressEnd}
                onMouseLeave={onTitlePressEnd}
                onTouchStart={onTitlePressStart}
                onTouchEnd={onTitlePressEnd}
              >{title}</span>
            )}

            {/* Custo da aba ativa (#4) */}
            {(() => {
              const c = (usageData.tab_usd || {})[activeKey]
              const est = !!activeTab?.costEstimated
              return c > 0 && hdrLevel === 0 ? (
                <span className="tab-cost-badge shrink-0" title={est ? 'Gasto desta aba (estimado por tokens × preço do modelo)' : 'Gasto desta aba'} style={{ fontSize: 11, color: 'var(--z400)' }}>
                  {(est ? '~' : '') + formatCost(c)}
                </span>
              ) : null
            })()}

            {/* Dropdown rápido de abas (#9) — só quando a barra de abas está oculta e há várias abas */}
            {tabBarHidden && tabOrder.length > 1 && (
              <div style={{ position: 'relative', flexShrink: 0 }}>
                <button
                  ref={tabJumpBtnRef}
                  onClick={() => setTabJumpOpen(o => !o)}
                  title="Trocar de aba"
                  aria-label={`Trocar de aba (${tabOrder.length} abertas)`}
                  data-testid="tab-jump"
                  className="tab-jump-btn focus:outline-none"
                >
                  <span>{tabOrder.length}</span>
                  <ChevronDown size={15} />
                </button>
                {tabJumpOpen && tabJumpBtnRef.current && createPortal(
                  <>
                    <div onClick={() => setTabJumpOpen(false)} style={{ position: 'fixed', inset: 0, zIndex: 1000 }} />
                    <div className="tab-jump-menu" data-testid="tab-jump-menu" style={(() => {
                      const r = tabJumpBtnRef.current.getBoundingClientRect()
                      return { top: r.bottom + 6, left: Math.max(8, Math.min(r.left, window.innerWidth - 248)) }
                    })()}>
                      {tabOrder.map(k => {
                        const tb = tabs[k]; if (!tb) return null
                        const isAct = k === activeKey
                        return (
                          <button
                            key={k}
                            onClick={() => { dispatch({ type: 'SWITCH_TAB', key: k }); setTabJumpOpen(false) }}
                            className={'tab-jump-item focus:outline-none' + (isAct ? ' on' : '')}
                          >
                            <span style={{ width: 8, height: 8, borderRadius: '50%', background: activeDotColor(tb, tabTags[k]), flexShrink: 0 }} />
                            <span className="truncate" style={{ flex: 1 }}>{tb.name}</span>
                            {tb.permId && <span><Icon name="warn" /></span>}
                            {!isAct && tb.unread && <span><Icon name="dot-ok" /></span>}
                          </button>
                        )
                      })}
                    </div>
                  </>,
                  document.body
                )}
              </div>
            )}

            {/* Separador */}
            <span className="hdr-sep shrink-0" aria-hidden="true">/</span>

            {/* Portas ativas — tap edita (PortEditSheet); toque longo abre URL */}
            {hdrLevel < 2 && activeTab?.ports && activeTab.ports.length > 0 && activeTab.ports.map(p => {
              const pressStart = () => { portLongPressRef.current = { p, t: setTimeout(() => { portLongPressRef.current = { p, fired: true }; setOpenPort(p) }, 500) } }
              const pressEnd = () => {
                const st = portLongPressRef.current
                if (st?.t) clearTimeout(st.t)
                if (st && !st.fired && st.p === p) setEditPort(p)
                portLongPressRef.current = null
              }
              return (
                <button
                  key={p}
                  onMouseDown={pressStart}
                  onMouseUp={pressEnd}
                  onMouseLeave={() => { if (portLongPressRef.current?.t) { clearTimeout(portLongPressRef.current.t); portLongPressRef.current = null } }}
                  onTouchStart={pressStart}
                  onTouchEnd={e => { e.preventDefault(); pressEnd() }}
                  className="port-chip-editable font-mono text-xs text-zinc-400 shrink-0 hover:text-zinc-200 transition-colors focus:outline-none"
                  title={`Tocar: trocar :${p}  ·  Toque longo: abrir URL`}
                >
                  :{p}
                  <Pencil size={10} className="port-chip-pencil" />
                </button>
              )
            })}

            {/* Botão + adicionar porta (vai para o menu ⋯ no mobile) */}
            {hdrLevel === 0 && <button
              onClick={() => setAddPortOpen(true)}
              title="Adicionar / gerenciar portas"
              aria-label="Adicionar ou gerenciar portas"
              className="hdr-desktop-only hdr-add-btn shrink-0 focus:outline-none"
            >
              +
            </button>}

            {/* Port alert: portas recém detectadas na conversa */}
            {hdrLevel < 2 && state.portSuggestions && state.portSuggestions[activeKey]?.length > 0 && (() => {
              const ports = state.portSuggestions[activeKey]
              return ports.map(p => (
                <button
                  key={p}
                  onClick={() => setOpenPort(p)}
                  className="flex items-center gap-1 rounded-md font-mono text-xs shrink-0 transition-colors focus:outline-none"
                  style={{ background: 'var(--green-dim)', color: 'rgb(52 211 153)', padding: '2px 8px', border: 'none', cursor: 'pointer' }}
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

            {/* Editor de porta (trocar número, validar, reconectar) */}
            {editPort != null && (
              <PortEditSheet
                port={editPort}
                onClose={() => setEditPort(null)}
                onOpenUrl={(p) => { setEditPort(null); setOpenPort(p) }}
              />
            )}

            {/* Espaçador: empurra o grupo da direita */}
            <div className="hdr-spacer" style={{ flex: 1, minWidth: 8 }} />

            {/* Seletor unificado modo+modelo (mobile): "◆ Claude · Auto ⌄" */}
            {hdrLevel < 2 && <button
              className="mode-chip shrink-0 hdr-mobile-only"
              onClick={() => setModeOpen(true)}
              title="Modelo e modo de permissão"
              style={{ fontSize: 11 }}
            >
              {tabProvider === 'antigravity' ? <Icon name="sparkles" /> : tabProvider === 'codex' ? <Icon name="circle-dot" /> : <Icon name="diamond" />}{' '}
              {planOn ? 'Plan' : autoLevel === 'tudo' ? 'Auto' : autoLevel === 'edicoes' ? 'Edições' : 'Seguro'} <Icon name="chevron-down" />
            </button>}

            {/* Badge do modo (Plan/Auto) — desktop */}
            {hdrLevel < 2 && <button
              className="mode-chip shrink-0 hdr-desktop-only"
              onClick={() => setModeOpen(true)}
              title={withShortcut('Modo de permissão / Plan', 'togglePlan')}
              style={{ fontSize: 11 }}
            >
              {planOn ? <><Icon name="copy" />{" Plan"}</> : autoLevel === 'tudo' ? <><Icon name="zap" />{" Auto"}</> : autoLevel === 'edicoes' ? <><Icon name="edit" />{" Edições"}</> : <Icon name="lock" />}
            </button>}

            {/* Indicadores de conexão SSE */}
            {sseDisconnected && (
              <span className="sse-offline-badge shrink-0" title="Sem conexão com o servidor" style={{ fontSize: 11 }}>
                <Icon name="warn" /> offline
              </span>
            )}
            {networkSlow && !sseDisconnected && (
              <span className="sse-slow-badge shrink-0" style={{ fontSize: 11 }}><Icon name="snail" /></span>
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

            {/* Badge de modelo — desktop (no mobile vive no seletor unificado) */}
            {hdrLevel > 0 ? null : tabProvider === 'antigravity' ? (
              <button
                onClick={() => setModelPickerOpen(true)}
                title={`Gemini — toque para trocar modelo\nAtual: ${geminiModel}`}
                className="hdr-desktop-only shrink-0 rounded-md border border-zinc-800 text-xs text-zinc-400 hover:border-zinc-700 hover:text-zinc-200 transition-colors focus:outline-none"
                style={{ background: 'transparent', cursor: 'pointer', padding: '2px 8px', whiteSpace: 'nowrap', opacity: switchingModel ? 0.6 : 1 }}
              >
                {switchingModel ? <Icon name="working" /> : <Icon name="sparkles" />} {geminiModel?.replace('gemini-', 'G').replace(/-/g, ' ')}
              </button>
            ) : (
              <button
                onClick={switchProvider}
                disabled={switchingProvider || !!activeTab?.busy}
                title={tabProvider === 'codex' ? 'Usando Codex — toque para alternar' : modelTooltip}
                className="hdr-desktop-only shrink-0 rounded-md border border-zinc-800 text-xs text-zinc-400 hover:border-zinc-700 hover:text-zinc-200 transition-colors focus:outline-none"
                style={{ background: 'transparent', cursor: activeTab?.busy ? 'not-allowed' : 'pointer', padding: '2px 8px', whiteSpace: 'nowrap', opacity: switchingProvider ? 0.6 : 1 }}
              >
                {switchingProvider ? '⟳ Trocando' : tabProvider === 'codex' ? <><Icon name="circle-dot" />{" Codex"}</> : <><Icon name="diamond" />{" "}{currentModelName}</>}
              </button>
            )}
            {/* Aviso discreto: selecionado ≠ em uso (modo manual) */}
            {hdrLevel === 0 && modelMismatch && (
              <button
                onClick={() => pickClaudeModel(activeTab.model)}
                disabled={switchingTabModel || !!activeTab?.busy}
                title={`Selecionado: ${modelNameFor(activeTab.model)} · em uso: ${modelNameFor(actualModelId)}\nToque para aplicar o modelo selecionado`}
                className="hdr-desktop-only shrink-0 rounded-md text-xs focus:outline-none"
                style={{ background: 'rgba(234,179,8,0.12)', color: 'var(--t-amber)', border: '1px solid rgba(234,179,8,0.35)', cursor: activeTab?.busy ? 'not-allowed' : 'pointer', padding: '2px 8px', whiteSpace: 'nowrap', opacity: switchingTabModel ? 0.6 : 1 }}
              >
                <Icon name="warn" /> Selecionado: {modelNameFor(activeTab.model).replace(/^Claude\s+/i, '')} · em uso: {modelNameFor(actualModelId).replace(/^Claude\s+/i, '')} — Aplicar
              </button>
            )}

            {/* Órbita Brain: Brain permanente do projeto */}
            {hdrLevel === 0 && activeTab?.path && <button className="hdr-desktop-only shrink-0 rounded-md border border-zinc-800 text-xs text-zinc-400 hover:border-zinc-700 hover:text-zinc-200 transition-colors focus:outline-none" style={{ background: 'transparent', cursor: 'pointer', padding: '2px 8px' }} data-testid="hdr-obrain" title="Brain do projeto" aria-label="Brain do projeto" onClick={() => { obrainSet({ project: activeTab.path, tab: 'chat' }); dispatch({ type: 'SET_SCREEN', screen: 'obrain' }) }}><Icon name="brain" /></button>}
            {hdrLevel === 0 && activeKey && <BrainSendButton tabKey={activeKey} iconOnly testid="hdr-brainsend" className="hdr-desktop-only shrink-0" label="Enviar ao Brain" />}

            {/* Browser por aba — desktop (no mobile vive no menu ⋯) */}
            {hdrLevel === 0 && <button
              className="mode-chip shrink-0 hdr-desktop-only"
              onClick={() => activeKey && dispatch({ type: 'BROWSER_TOGGLE', key: activeKey })}
              title={activeTab?.browserOpen ? 'Fechar browser' : 'Abrir browser'}
              style={{
                fontSize: '13px', padding: '2px 7px',
                opacity: activeTab?.browserOpen ? 1 : 0.7,
                background: activeTab?.browserOpen ? 'rgba(52,211,153,0.12)' : undefined,
                color: activeTab?.browserOpen ? 'rgb(52 211 153)' : undefined,
              }}
            >
              <Icon name="globe" />
            </button>}

            {/* Nova aba — só quando a barra de abas de cima está oculta (desktop) */}
            {tabBarHidden && hdrLevel === 0 && (
              <button
                className="mode-chip shrink-0 hdr-desktop-only"
                onClick={newTab}
                title="Nova aba"
                style={{ padding: '2px 6px', display: 'flex', alignItems: 'center' }}
              >
                <Plus size={15} />
              </button>
            )}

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
              <Icon name="copy" /> {planOn ? 'Desligar Plan mode' : 'Ligar Plan mode (só ler/planejar)'}
            </button>

            {!planOn && (
              <>
                <div className="menu-section-title">Aprovação automática</div>
                {[
                  { level: 'perguntar', icon: <Icon name="lock" />, label: 'Pedir permissão para tudo' },
                  { level: 'edicoes',   icon: <Icon name="edit" />, label: 'Auto-aprovar edições de arquivo' },
                  { level: 'tudo',      icon: <Icon name="zap" />, label: 'Auto-aprovar tudo' },
                ].map(({ level, icon, label }) => (
                  <button
                    key={level}
                    className={'menu-item' + (autoLevel === level ? ' menu-item--active' : '')}
                    onClick={() => { setAutoLevel(level); setModeOpen(false) }}
                  >
                    {icon} {label} {autoLevel === level ? <Icon name="check" /> : ''}
                  </button>
                ))}
              </>
            )}

            {/* Modelo / provedor — aparece no sheet unificado (mobile) */}
            <div className="menu-section-title hdr-mobile-only">Modelo</div>
            <div className="hdr-mobile-only" style={{ flexDirection: 'column', alignItems: 'stretch' }}>
              {tabProvider === 'antigravity' ? (
                GEMINI_MODELS.map(m => (
                  <button
                    key={m.value}
                    className={'menu-item' + (geminiModel === m.value ? ' menu-item--active' : '')}
                    onClick={() => { switchModel(m.value); setModeOpen(false) }}
                  >
                    <Icon name="sparkles" /> {m.label} {geminiModel === m.value ? <Icon name="check" /> : ''}
                  </button>
                ))
              ) : (
                <button
                  className="menu-item"
                  disabled={switchingProvider || !!activeTab?.busy}
                  onClick={() => { switchProvider(); setModeOpen(false) }}
                >
                  {tabProvider === 'codex' ? <><Icon name="circle-dot" />{" Codex — trocar para Claude"}</> : <><Icon name="diamond" />{" Claude — trocar para Codex"}</>}
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ── Bottom-sheet "Mais opções" (⋯) ─────────────────────────────── */}
      {moreOpen && (() => {
        const cost = (usageData?.tab_usd || {})[activeKey]
        const canRepeat = !activeTab?.busy && (activeTab?.items || []).some(it => it.type === 'user')
        const IC = { size: 18, strokeWidth: 1.75 }
        const closeSheet = () => { setMoreOpen(false); setMoreView('main') }
        return (
          <div className="menu-overlay" onClick={closeSheet}>
            <div className="menu-sheet" onClick={e => e.stopPropagation()} {...moreSwipe}>
              <div className="menu-handle" />

              {moreView === 'model' ? (
                /* ── Subtela: escolher modelo do Claude ───────────────── */
                <div className="sheet-view" key="model">
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '0 4px 10px' }}>
                    <button
                      onClick={() => setMoreView('main')}
                      style={{ display: 'flex', alignItems: 'center', gap: 4, background: 'none', border: 'none', color: 'var(--muted)', fontSize: 15, cursor: 'pointer', padding: '4px 6px' }}
                    >
                      <ChevronLeft size={20} /> Voltar
                    </button>
                    <span style={{ flex: 1, textAlign: 'center', paddingRight: 48, fontSize: 15, fontWeight: 600 }}>Modelo</span>
                  </div>

                  {loadingModels && (
                    <div style={{ color: 'var(--muted)', fontSize: 13, textAlign: 'center', padding: '16px 0' }}>Carregando…</div>
                  )}

                  {!loadingModels && (
                    <div className="model-list" data-testid="model-list">
                      {claudeModelList.map(m => {
                        const inUse = m.id === currentModelId         // o que a sessão reporta
                        const isSelected = m.id === activeTab?.model   // escolha explícita do usuário
                        const isDefault = m.id === defaultModelId
                        const unavailable = m.available === false
                        const info = modelRowInfo(m)
                        return (
                          <div key={m.id} className={'model-row' + (inUse ? ' model-row--active' : '') + (unavailable ? ' model-row--off' : '')}>
                            <button
                              className="model-row-main"
                              disabled={switchingTabModel || unavailable}
                              onClick={() => pickClaudeModel(m.id)}
                              title={m.id}
                            >
                              <span className="model-row-top">
                                <span className="model-row-name">{m.name}</span>
                                {isDefault && <span data-testid="default-badge" className="model-badge model-badge--def">padrão</span>}
                                {inUse && <span className="model-badge model-badge--use">em uso</span>}
                                {isSelected && !inUse && <span className="model-badge model-badge--sel">selecionado</span>}
                                {inUse && !isSelected && <span className="model-badge">{isAutoModel ? 'Auto' : 'sessão'}</span>}
                                {unavailable && <span data-testid="unavailable-badge" className="model-badge model-badge--err">indisponível na sua conta</span>}
                                {m.is_new && <span data-testid="new-badge" className="model-badge model-badge--new">novo</span>}
                                {m.verified === false && !unavailable && <span data-testid="unverified-badge" className="model-badge model-badge--unv" title="O Claude Code instalado não listou este modelo; o acesso só se confirma ao usar">não verificado</span>}
                              </span>
                              {info.desc && <span className="model-row-desc">{info.desc}</span>}
                              {(info.ctx || info.price) && (
                                <span className="model-row-meta">{[info.ctx, info.price].filter(Boolean).join(' · ')}</span>
                              )}
                              {m.cli_warning && <span className="model-row-warn" data-testid="cli-warning"><Icon name="warn" /> {m.cli_warning}</span>}
                            </button>
                            {inUse && <Check size={16} className="model-row-check" aria-hidden="true" />}
                            {!isDefault && !unavailable && (
                              <button
                                className="model-row-star"
                                onClick={() => setAsDefaultModel(m.id, m.name)}
                                title="Definir como padrão das abas novas"
                                aria-label={`Definir ${m.name} como padrão`}
                              >
                                <Star size={16} />
                              </button>
                            )}
                          </div>
                        )
                      })}
                    </div>
                  )}

                  {!loadingModels && (
                    <ModelCatalogBar
                      catalog={claudeModels?.claude?.catalog}
                      refreshing={refreshingModels}
                      onRefresh={refreshCatalog}
                      busy={switchingTabModel}
                      useLabel="Usar nesta aba"
                      onUseCustom={id => pickClaudeModel(id, { custom: true })}
                    />
                  )}

                  {!loadingModels && claudeModelList.length === 0 && (
                    <div style={{ color: 'var(--muted)', fontSize: 13, textAlign: 'center', padding: '16px 0' }}>
                      Nenhum modelo disponível.
                    </div>
                  )}
                </div>
              ) : (
                /* ── Tela principal do menu ───────────────────────────── */
                <div className="sheet-view" key="main">
                  {activeKey && (
                    <button className="menu-item" data-testid="more-brainsend" onClick={() => { closeSheet(); openBrainSend({ tabKey: activeKey, scope: 'last' }) }}>
                      <Icon name="send" /> Enviar ao Brain
                    </button>
                  )}
                  {/* Ações movidas do header no mobile */}
                  {hdrLevel >= 2 && (
                    <button
                      className="menu-item"
                      data-testid="more-mode"
                      onClick={() => { closeSheet(); setModeOpen(true) }}
                    >
                      <Zap {...IC} /> Modo: {planOn ? 'Plan' : autoLevel === 'tudo' ? 'Auto' : autoLevel === 'edicoes' ? 'Edições' : 'Seguro'}
                    </button>
                  )}
                  {hdrLevel >= 1 && (
                    <>
                      <button
                        className="menu-item"
                        data-testid="more-ports"
                        onClick={() => { closeSheet(); setAddPortOpen(true) }}
                      >
                        <Plus {...IC} />
                        {(activeTab?.ports || []).length > 0
                          ? 'Portas: ' + activeTab.ports.map(p => ':' + p).join(' ') + ' · gerenciar'
                          : 'Adicionar / gerenciar portas'}
                      </button>
                      <button
                        className="menu-item"
                        data-testid="more-brain"
                        onClick={() => { closeSheet(); if (activeTab?.path) { obrainSet({ project: activeTab.path, tab: 'chat' }); dispatch({ type: 'SET_SCREEN', screen: 'obrain' }) } }}
                      >
                        <Icon name="brain" /> Brain do projeto
                      </button>
                      <button
                        className="menu-item"
                        onClick={() => { closeSheet(); activeKey && dispatch({ type: 'BROWSER_TOGGLE', key: activeKey }) }}
                      >
                        <Globe {...IC} /> {activeTab?.browserOpen ? 'Fechar browser' : 'Abrir browser'}
                      </button>
                      <button
                        className="menu-item"
                        onClick={() => { closeSheet(); newTab() }}
                      >
                        <Plus {...IC} /> Nova aba
                      </button>
                    </>
                  )}

                  {/* Custo da aba (info) */}
                  {cost > 0 && (
                    <div style={{ padding: '4px 16px 8px', display: 'flex', alignItems: 'center', gap: 6 }}>
                      <span className="chat-cost-badge" title="Custo acumulado desta aba">{formatCost(cost)}</span>
                      <span style={{ fontSize: '12px', color: 'var(--muted)' }}>custo desta aba</span>
                    </div>
                  )}

                  {/* Modelo do Claude — abre subtela */}
                  {tabProvider === 'claude' && (
                    <button
                      className="menu-item"
                      onClick={() => { setMoreView('model'); loadClaudeModels() }}
                    >
                      <Cpu {...IC} />
                      <span style={{ flex: 1, textAlign: 'left' }}>Modelo: {currentModelName || '—'}</span>
                      <ChevronRight size={18} style={{ color: 'var(--muted)' }} />
                    </button>
                  )}

                  {tabProvider === 'claude' && (
                    <button
                      className="menu-item"
                      data-testid="avoid-bg-toggle"
                      onClick={() => toggleAvoidBg()}
                    >
                      <Check {...IC} style={{ opacity: activeTab?.avoidBg ? 1 : 0.2 }} />
                      <span style={{ flex: 1, textAlign: 'left' }}>Evitar tarefas em segundo plano{activeTab?.avoidBg ? ': ligado' : ''}</span>
                    </button>
                  )}

                  {/* Ações da sessão */}
                  <button
                    className="menu-item"
                    onClick={() => { closeSheet(); dispatch({ type: 'SET_SCREEN', screen: 'session_history' }) }}
                  >
                    <History {...IC} /> Histórico de sessões
                  </button>

                  <button
                    className="menu-item"
                    onClick={() => { closeSheet(); setPromptsOpen(true) }}
                    disabled={userPrompts.length === 0}
                    style={{ opacity: userPrompts.length === 0 ? 0.4 : 1 }}
                  >
                    <FileText {...IC} /> Meus prompts{userPrompts.length > 0 ? ` (${userPrompts.length})` : ''}
                  </button>

                  {canRepeat && (
                    <button
                      className="menu-item"
                      onClick={() => { closeSheet(); repeatLastTask() }}
                    >
                      <History {...IC} /> Repetir última tarefa
                    </button>
                  )}

                  <button
                    className="menu-item"
                    onClick={() => { closeSheet(); hasTemplate ? clearTemplate() : saveTemplate() }}
                  >
                    <Star {...IC} /> {hasTemplate ? 'Remover template desta aba' : 'Salvar último prompt como template'}
                  </button>

                  {activeKey && (activeTab?.items || []).length > 0 && (
                    <a
                      className="menu-item"
                      href={`/api/sessions/export?key=${encodeURIComponent(activeKey)}&t=${encodeURIComponent(T)}`}
                      download
                      onClick={closeSheet}
                      style={{ textDecoration: 'none', color: 'inherit' }}
                    >
                      <Download {...IC} /> Exportar conversa (.md)
                    </a>
                  )}

                  {/* Visualização / projeto */}
                  {weburl && (
                    <a
                      className="menu-item"
                      href={weburl}
                      target="_blank"
                      rel="noopener noreferrer"
                      onClick={closeSheet}
                      style={{ textDecoration: 'none', color: 'inherit' }}
                    >
                      <Globe {...IC} /> Abrir site do projeto
                    </a>
                  )}

                  <button
                    className="menu-item"
                    onClick={() => { closeSheet(); dispatch({ type: 'TOGGLE_FOCUS_MODE' }) }}
                  >
                    <Telescope {...IC} /> {focusMode ? 'Desativar focus mode' : 'Ativar focus mode (oculta abas)'}
                  </button>

                  {tabProvider === 'claude' && (
                    <button
                      className="menu-item"
                      onClick={async () => {
                        try {
                          const r = await apiFetch(`/api/attachments_usage?key=${encodeURIComponent(activeKey)}`)
                          const d = await r.json()
                          dispatch({ type: 'SET_FLASH', flash: { text: `Anexos deste projeto: ${d.human || '0 B'}`, kind: 'ok', duration: 4000 } })
                        } catch { /* ignore */ }
                      }}
                    >
                      <Paperclip {...IC} /> Espaço de anexos
                    </button>
                  )}
                  {tabProvider === 'claude' && (
                    <button
                      className="menu-item"
                      onClick={async () => {
                        try {
                          const r = await api('/api/attachments_clear', { key: activeKey })
                          dispatch({ type: 'SET_FLASH', flash: { text: `Anexos apagados (${r.human || '0 B'} liberados)`, kind: 'ok', duration: 4000 } })
                          closeSheet()
                        } catch { dispatch({ type: 'SET_FLASH', flash: { text: 'Erro ao limpar anexos', kind: 'err' } }) }
                      }}
                    >
                      <Trash2 {...IC} /> Limpar anexos agora
                    </button>
                  )}

                  {/* Divisor + ação destrutiva */}
                  <div className="menu-divider" />
                  <button
                    className="menu-item menu-item--danger"
                    onClick={handleCloseTabFromMenu}
                  >
                    <Trash2 {...IC} /> Fechar aba
                  </button>
                </div>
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
              <Icon name="settings" /> Confirmar implementação
            </div>
            {planPoints.length > 0 ? (
              <div style={{ padding: '8px 16px 4px', display: 'flex', flexDirection: 'column', gap: '6px' }}>
                <div style={{ fontSize: '12px', color: 'var(--muted)', marginBottom: '4px' }}>
                  Pontos do plano detectados:
                </div>
                {planPoints.slice(0, 8).map((p, i) => (
                  <div key={i} style={{
                    fontSize: '12px', color: 'var(--fg)',
                    padding: '6px 10px', background: 'rgba(var(--ov), 0.05)',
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
              ><Icon name="arrow-left" /> Revisar plano</button>
              <button
                onClick={advanceToPipeline}
                style={{
                  flex: 1, padding: '12px 0', borderRadius: '10px',
                  background: 'var(--green-dim)', color: 'var(--t-green)',
                  border: '1px solid #16a34a', cursor: 'pointer',
                  fontWeight: 700, fontSize: '13px', textAlign: 'center',
                }}
              ><Icon name="done" /> Implementar agora</button>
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
              <Icon name="sparkles" /> Trocar modelo Gemini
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
                  {geminiModel === m.value ? <><Icon name="check" />{" "}</> : ''}{m.label}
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
      {PIPELINE_ENABLED && pipeline?.active && pipeline._restored && (
        <div style={{
          background: 'var(--purple-dim)', borderBottom: '2px solid #6d28d9',
          padding: '10px 16px', display: 'flex', alignItems: 'center', gap: '10px',
          flexShrink: 0,
        }}>
          <span style={{ fontSize: '16px' }}><Icon name="refresh" /></span>
          <div style={{ flex: 1, fontSize: '12px', color: 'var(--t-violet)', lineHeight: 1.4 }}>
            <strong>Pipeline ativo restaurado</strong> — etapa: <em>{pipeline.stage?.replace('_', ' ')}</em>
            {pipeline.task ? ` · "${pipeline.task.slice(0, 50)}${pipeline.task.length > 50 ? '…' : ''}"` : ''}
          </div>
          <button onClick={acknowledgeResume} style={{
            fontSize: '11px', padding: '4px 10px', borderRadius: '6px',
            background: 'var(--purple-dim)', color: 'var(--t-violet)',
            border: '1px solid #6d28d9', cursor: 'pointer', whiteSpace: 'nowrap',
          }}><Icon name="check" /> Ok, continuar</button>
          <button onClick={exitPipeline} style={{
            fontSize: '11px', padding: '4px 10px', borderRadius: '6px',
            background: 'rgba(var(--ov), 0.06)', color: 'rgba(var(--ov), 0.4)',
            border: '1px solid rgba(var(--ov), 0.12)', cursor: 'pointer',
          }}><Icon name="x" /></button>
        </div>
      )}

      {PIPELINE_ENABLED && <PipelineStatusBar onAdvance={advanceToPipeline} onAdvanceRequest={requestAdvanceToPipeline} onExit={exitPipeline} />}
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
            <span><Icon name="chat" /> Esta conversa começou com:</span>
            <em>&quot;{_hint}&quot;</em>
            <span style={{ fontSize: '0.7rem', opacity: 0.5, marginTop: 2 }}>toque para ver histórico →</span>
          </div>
        ) : null
      })()}
      <div onTouchStart={onChatTouchStart} onTouchEnd={onChatTouchEnd} style={{ display: 'contents' }}>
        <MessageLog ref={logRef} />
      </div>
      <BrowserPanel />
      <ModelUnavailableCard
        ev={activeTab?.modelUnavailable}
        busy={switchingTabModel}
        onSwitchDefault={ev => pickClaudeModel(ev.default_model, { resend: !!ev.can_resend })}
        onChoose={() => { setMoreOpen(true); setMoreView('model'); loadClaudeModels() }}
        onOpenRuntime={() => { dispatch({ type: 'SET_SCREEN', screen: 'settings' }); setTimeout(() => window.dispatchEvent(new CustomEvent('orbita-settings-section', { detail: 'diagnostico' })), 0) }}
        onDismiss={() => activeKey && dispatch({ type: 'DISMISS_MODEL_UNAVAILABLE', key: activeKey })}
      />
      {activeTab?.missing && (
        <MissingFolderCard tabKey={activeKey} path={activeTab.missingPath || activeTab.path}
          onClose={() => closeTab(activeKey, { skipConfirm: true })} />
      )}
      <BgTasksBar />
      <PermissionPanel />
      {PIPELINE_ENABLED && <TestModePanel onSuccess={pipelineTestSuccess} onFailure={pipelineTestFailure} />}
      {PIPELINE_ENABLED && !focusMode && <SuggestionsPanel
        onImplement={pipelineImplementSelected}
        onNextRound={pipelineNextRound}
        onFinalize={pipelineFinalize}
        onRetry={pipelineRetrySuggestions}
      />}
      <QuickPromptsBar />
      <StagedFileChip />
      <RunStatusStrip />
      <ExecHealthPanel />
      <InputBar />
      <FilePreviewModal />

      {/* ── Status bar (rodapé) ────────────────────────────────────────── */}
      {!focusMode && (() => {
        const sessionCost = (usageData?.tab_usd || {})[activeKey] || 0
        return (
          <div
            className="flex shrink-0 items-center gap-4 px-4 py-1 text-xs text-zinc-600"
            style={{ borderTop: '1px solid var(--z800)', background: 'var(--z950)' }}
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
            <span className="hdr-desktop-only">ctrl+k comandos</span>
            <button
              className="footer-cmd-btn hdr-mobile-only"
              onClick={() => dispatch({ type: 'SET_MENU', open: true })}
              title="Abrir paleta de comandos"
            >
              ⌘ Comandos
            </button>
          </div>
        )
      })()}
    </div>
  )
}
