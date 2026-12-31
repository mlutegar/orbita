import React, { createContext, useContext, useReducer, useEffect, useRef, useCallback } from 'react'
import { api, T } from '../api'
import { mergeDone, doneKind } from '../utils/bgTasks'
import { pruneTabOrder, canCreateTabFromEvent } from '../utils/tabOrder'
import { PIPELINE_ENABLED } from '../config/flags'
import { IS_SECONDARY } from '../utils/windowScope'
import { useAuthContext } from './AuthContext'
import { nextUiMode } from '../utils/sidebarModes'
import { resolveStartScreen, readStartPref, readLastMode, writeLastMode, modeOfScreen } from '../utils/startScreen'

// ── Enum de tipos de mensagem (use em vez de strings literais) ────────────────
export const MSG_TYPE = {
  USER: 'user',
  ASSISTANT: 'assistant',
  SYS: 'sys',
  TOOL: 'tool',
  ERROR: 'error',
}

function defaultPipeline() {
  return { active: false, stage: null, suggestions: [], awaitingAdvance: false }
}

// Terminal roda vários slots por aba; a aba fica "rodando" se qualquer slot roda.
function anyTermRunning(terms) {
  return Object.values(terms || {}).some(t => t && t.running)
}

export const GROUP_COLORS = ['#e85d5d','#e8965d','#d4c94a','#5de87a','#4ab8e8','#a87de8','#e85db8','#5de8d1']

// Vocabulário fixo de status das abas (deve casar com TAG_VALUES no backend).
// A ordem também define o "avanço" natural do fluxo de trabalho.
export const TAG_ORDER = ['planejando', 'implementando', 'testando', 'pensando melhorias', 'melhorando', 'finalizado']
const tagRank = t => TAG_ORDER.indexOf(t)

// Decide se vale sugerir `tag` para a aba `key`: só avança (nunca regride),
// não repete o status atual e respeita o que o usuário já dispensou.
function proposeTag(state, key, tag) {
  if (!key || !state.tabs[key]) return null
  const cur = state.tabTags[key]
  if (cur === tag) return null
  if (cur && tagRank(cur) >= tagRank(tag)) return null
  if (state.tagSuggestDismissed.includes(`${key}:${tag}`)) return null
  return { key, tag }
}

function initTheme() {
  try {
    const saved = localStorage.getItem('theme')
    if (saved) return saved
    // Sem tema salvo → seguir a preferência do sistema na 1ª abertura.
    if (window.matchMedia?.('(prefers-color-scheme: light)').matches) return 'light'
    return 'dark'
  } catch { return 'dark' }
}

function initTabOrder() {
  try { return JSON.parse(localStorage.getItem('tabOrder') || '[]') } catch { return [] }
}

function initActiveKey() {
  try { return localStorage.getItem('activeKey') || null } catch { return null }
}

// P57 — grupos vêm SÓ do servidor. O localStorage de versões antigas (tabGroups etc.) era
// reenviado ao servidor quando ele estava vazio e ressuscitava grupos apagados: descartamos.
function dropLegacyGroupStorage() {
  try { ['tabGroups', 'tabGroupAssign', 'tabGroupOrder', 'collapsedGroups'].forEach(k => localStorage.removeItem(k)) } catch {}
}
dropLegacyGroupStorage()

function initTagFilters() {
  // { [groupId]: ['implementando', ...] } — tags ocultas por grupo (pref local).
  try {
    const v = JSON.parse(localStorage.getItem('tagFilters') || '{}')
    return v && typeof v === 'object' ? v : {}
  } catch { return {} }
}

function initSidebarCollapsed() {
  try { return localStorage.getItem('sidebarCollapsed') === '1' } catch { return false }
}

function initTabBarMode() {
  // 'hidden' (sempre oculta) | 'mobile' (oculta só no celular) | 'shown' (sempre visível)
  // Default: 'hidden' — troca de aba pelo sidebar.
  try {
    const v = localStorage.getItem('tabBarMode')
    if (v === 'hidden' || v === 'mobile' || v === 'shown') return v
    // Migração do flag antigo booleano.
    const old = localStorage.getItem('hideTabBar')
    if (old === '0') return 'shown'
    return 'hidden'
  } catch { return 'hidden' }
}

function initSidebarWidth() {
  try {
    const v = Number(localStorage.getItem('sidebarWidth'))
    return v >= 180 && v <= 420 ? v : 230  // valida range ao carregar
  } catch { return 230 }
}

// P45: abas "Arquivos · <projeto>" (uma por projeto). Só no aparelho; não vão para o servidor.
function initFileTabs() {
  try {
    const v = JSON.parse(localStorage.getItem('fileTabs') || '{}')
    return v && typeof v === 'object' && !Array.isArray(v) ? v : {}
  } catch { return {} }
}

function initRecentlyClosed() {
  try { return JSON.parse(localStorage.getItem('recentlyClosed') || '[]') } catch { return [] }
}

// Regex de detecção de porta compilada uma vez (fora do reducer para não recompilar a cada msg)
const PORT_DETECT_RE = /(?:localhost|127\.0\.0\.1|0\.0\.0\.0):(\d{2,5})|(?:--port|-p)\s+(\d{2,5})|(?:porta|port|rodando em|running on|listening on)[^\d]*(\d{2,5})/gi

/** Extrai o caminho (path) de uma tab key composta "path::uuid". */
export const getPathFromKey = key => (key || '').split('::')[0]

const initialState = {
  screen: 'picker',
  bootHold: false,        // P10.1.25: true enquanto a tela inicial da abertura (Home/Brain) não foi deixada pelo usuário
  lastAbasScreen: null,   // P10.1.25: última tela do modo Abas (para o alternador Abas | Brain)
  tabs: {},
  recentlyClosed: initRecentlyClosed(),  // [{ key, name, path }, ...] — legado (local); a fonte da verdade agora é closedTabs
  closedTabs: [],  // P08: abas fechadas recuperáveis (do servidor; últimas 50) — [{ key, name, project_name, path, group_*, model, closed_at, ... }]
  tabOrder: initTabOrder(),
  activeKey: initActiveKey(),
  fileTabs: initFileTabs(),        // P45: { [caminhoDoProjeto]: { path, name } }
  activeFilesProject: null,        // P45: projeto cuja aba Arquivos está em foco (screen === 'files')
  filesOpenReq: null,              // P45: { project, rel, n } pedido para abrir um arquivo na aba Arquivos
  openingNew: false,
  projectRenameRequest: null,  // { path, name, folderName, renamed } — modal global "Renomear projeto" (P34)
  tabNameRequest: null,   // { mode: 'duplicate' | 'rename', key } — modal global de nome de aba
  openFailed: null,   // { title, message, next_step, code } quando uma aba não pôde abrir
  autoOn: false,
  autoLevel: 'tudo',   // perguntar | edicoes | tudo
  usageData: { session_usd: 0, total_usd: 0, by_project: {}, by_day: {}, tab_usd: {} },
  folders: [],
  quickPrompts: [],
  toastKey: null,
  flash: null,   // aviso transitório central: { text, kind } | null
  showUsage: false,
  menuOpen: false,   // menu global (☰) aberto
  promptHistoryOpen: false,  // histórico de prompts (Ctrl+H)
  sidebarCollapsed: initSidebarCollapsed(),  // sidebar desktop colapsada
  sidebarWidth: initSidebarWidth(),          // largura expandida (px)
  sidebarOpen: false,                        // sidebar mobile aberta (overlay)
  stagedFiles: [],   // anexos em stage: [{ id, name, path, size, type, loading }]
  prefillInput: null,
  downloadPath: null,
  theme: initTheme(),
  portConflicts: [],   // [{key, ports, conflicts}] — avisos de conflito de porta
  portSuggestions: {},  // { [key]: [porta, ...] } — portas detectadas na conversa
  tsIp: null,    // IP Tailscale do servidor (100.x) — para links mobile
  lanIp: null,   // IP LAN do servidor — fallback local
  projectNotes: {},    // norm(path) -> { notes, shortcuts:[{name,cmd}] }
  contexts: { global: [], projects: {}, sessions: {} },  // contextos fixos injetados antes de cada mensagem
  sseDisconnected: false,
  focusMode: false,  // oculta TabBar para leitura sem distração
  tabBarMode: initTabBarMode(),  // 'hidden' | 'mobile' | 'shown' — exibição da barra de abas de cima
  tabBarHintSeen: (() => { try { return localStorage.getItem('tabBarHintSeen') === '1' } catch { return true } })(),
  tabDrafts: {},   // key -> bool: aba tem rascunho não enviado
  tabServerDrafts: {},   // key -> string: rascunho sincronizado do servidor (entre dispositivos)
  backend: 'claude',
  claudeModel: 'claude-sonnet-5-5',
  codexModel: 'Codex',
  geminiModel: 'gemini-2.0-flash',
  pipelinePending: false,      // true quando usuário escolheu "Linha de Produção" antes de abrir projeto
  pipelineSummaryFirst: false, // true quando usuário quer resumo do projeto antes de planejar
  // ── Grupos de abas (client-side, persistidos no localStorage) ──────────
  tabGroups: {},         // { [groupId]: { id, name, color } } — vem do servidor
  tabGroupAssign: {}, // { [tabKey]: groupId }
  tabGroupOrder: [],   // [groupId, ...]
  collapsedGroups: [], // [groupId, ...]
  removedGroups: [],    // P57: ids apagados neste aparelho (o servidor registra e não deixa voltar)
  tagFilters: initTagFilters(),           // { [groupId]: ['tag oculta', ...] } — pref local por dispositivo
  pendingNewGroupId: null,
  // ── Tags de status por aba (sincronizadas via servidor) ────────────────
  tabTags: {},   // { [tabKey]: 'planejando' | 'implementando' | 'melhorando' | 'finalizado' }
  // Sugestão de auto-avanço de status (não intrusiva; pede um toque p/ confirmar).
  tagSuggest: null,          // { key, tag } | null
  tagSuggestDismissed: [],   // ['<key>:<tag>', ...] já dispensados nesta sessão
}

// Actions que alteram a organização compartilhada (grupos + ordem/aba ativa) e
// devem ser sincronizadas ao servidor para o celular ver o mesmo do PC.
const GROUP_MUTATIONS = new Set([
  'GROUP_CREATE', 'GROUP_RENAME', 'GROUP_DELETE', 'GROUP_SET_COLOR',
  'GROUP_REORDER', 'GROUP_ASSIGN_TAB', 'GROUP_TOGGLE_COLLAPSE',
  'SET_TAB_ORDER', 'SET_ACTIVE_KEY', 'UPSERT_TAB', 'REMOVE_TAB',
])

function reducer(state, action) {
  let next = _reducer(state, action)
  // P10.1.25: lembra a última tela do modo Abas (a troca Brain → Abas volta exatamente para ela)
  if (next !== state && next.screen !== state.screen && modeOfScreen(next.screen) === 'abas') {
    next = { ...next, lastAbasScreen: next.screen }
  }
  // P10.1.36: modo da barra lateral. Configurações (tela global) mantém o modo de onde o usuário veio.
  if (next !== state && next.screen !== state.screen) {
    next = { ...next, uiMode: nextUiMode(state.uiMode, state.screen, next.screen, modeOfScreen) }
  }
  // Marca a origem da última alteração para o efeito de sincronização saber se
  // deve empurrar ao servidor ('local') ou não ('server').
  if (next !== state && GROUP_MUTATIONS.has(action.type)) {
    return { ...next, _groupsSource: 'local' }
  }
  return next
}

function _reducer(state, action) {
  switch (action.type) {
    case 'SET_SCREEN':
      return { ...state, screen: action.screen === 'pipeline_manager' && !PIPELINE_ENABLED ? 'picker' : action.screen, menuOpen: false, bootHold: false }

    case 'SET_MENU':
      return { ...state, menuOpen: action.open }

    case 'SET_PROMPT_HISTORY':
      return { ...state, promptHistoryOpen: action.open }

    case 'SET_SIDEBAR': {
      const sidebarCollapsed = action.collapsed != null ? action.collapsed : !state.sidebarCollapsed
      try { localStorage.setItem('sidebarCollapsed', sidebarCollapsed ? '1' : '0') } catch {}
      return { ...state, sidebarCollapsed }
    }

    case 'SIDEBAR_TOGGLE':
      return { ...state, sidebarOpen: !state.sidebarOpen }

    case 'SIDEBAR_CLOSE':
      return { ...state, sidebarOpen: false }

    case 'SET_SIDEBAR_WIDTH': {
      const sidebarWidth = Math.max(180, Math.min(420, action.width))
      try { localStorage.setItem('sidebarWidth', String(sidebarWidth)) } catch {}
      return { ...state, sidebarWidth }
    }

    case 'SET_FOLDERS':
      // P54: resposta de erro (401) não traz 'folders'; nunca deixa undefined (quebrava .filter)
      return { ...state, folders: Array.isArray(action.folders) ? action.folders : [] }

    case 'SET_QUICK_PROMPTS':
      return { ...state, quickPrompts: action.quickPrompts }

    case 'SET_TABS':
      return { ...state, tabs: action.tabs }

    case 'SET_TAB_ORDER':
      return { ...state, tabOrder: action.tabOrder }

    // ── P45: aba Arquivos por projeto ────────────────────────────────────
    case 'FILES_OPEN': {
      const project = String(action.project || '')
      if (!project) return state
      const prev = state.fileTabs[project]
      const fileTabs = prev && prev.name === (action.name || prev.name)
        ? state.fileTabs
        : { ...state.fileTabs, [project]: { path: project, name: action.name || prev?.name || project.split(/[\\/]/).filter(Boolean).pop() || project } }
      return {
        ...state, fileTabs, screen: 'files', menuOpen: false, sidebarOpen: false, activeFilesProject: project,
        filesOpenReq: action.rel ? { project, rel: action.rel, n: Date.now() + Math.random() } : state.filesOpenReq,
      }
    }

    case 'FILES_CLOSE': {
      if (!state.fileTabs[action.project]) return state
      const fileTabs = { ...state.fileTabs }
      delete fileTabs[action.project]
      const wasActive = state.activeFilesProject === action.project
      const keys = Object.keys(fileTabs)
      const next = { ...state, fileTabs }
      if (!wasActive) return next
      if (keys.length && state.screen === 'files') return { ...next, activeFilesProject: keys[keys.length - 1] }
      return {
        ...next, activeFilesProject: null,
        screen: state.screen === 'files' ? (state.activeKey && state.tabs[state.activeKey] ? 'chat' : 'picker') : state.screen,
      }
    }

    case 'SET_ACTIVE_KEY':
      return { ...state, activeKey: action.key }

    // P10.1.12: enquanto o Brain inicia uma execução, a aba técnica nasce mas a tela NÃO sai do Brain
    case 'HOLD_SCREEN':
      return state.holdScreen === !!action.value ? state : { ...state, holdScreen: !!action.value }

    case 'TOGGLE_FOCUS_MODE':
      return { ...state, focusMode: !state.focusMode }

    case 'SET_TABBAR_MODE': {
      const order = ['hidden', 'mobile', 'shown']
      const tabBarMode = action.mode && order.includes(action.mode)
        ? action.mode
        : order[(order.indexOf(state.tabBarMode) + 1) % order.length]  // cicla se não vier modo
      try { localStorage.setItem('tabBarMode', tabBarMode) } catch {}
      return { ...state, tabBarMode }
    }

    case 'TABBAR_HINT_SEEN': {
      try { localStorage.setItem('tabBarHintSeen', '1') } catch {}
      return { ...state, tabBarHintSeen: true }
    }

    case 'SET_PROJECT_RENAME_REQUEST':
      return { ...state, projectRenameRequest: action.value || null }

    case 'SET_TAB_NAME_REQUEST':
      return { ...state, tabNameRequest: action.value || null }

    case 'SET_OPEN_FAILED':
      return { ...state, openFailed: action.value || null, openingNew: false }

    case 'SET_OPENING_NEW':
      // Ao cancelar abertura de nova aba, limpa o grupo pendente para não
      // associar acidentalmente a próxima aba aberta por outro motivo.
      return { ...state, openingNew: action.value, pendingNewGroupId: action.value ? state.pendingNewGroupId : null }

    case 'UPSERT_TAB': {
      const tabs = { ...state.tabs, [action.tab.key]: action.tab }
      const tabOrder = state.tabOrder.includes(action.tab.key)
        ? state.tabOrder
        : [...state.tabOrder, action.tab.key]
      return { ...state, tabs, tabOrder }
    }

    case 'REMOVE_TAB': {
      const closingTab = state.tabs[action.key]
      const recentlyClosed = closingTab
        ? [{ key: action.key, name: closingTab.name || 'sem nome', path: closingTab.path || '' },
           ...(state.recentlyClosed || []).filter(r => r.key !== action.key)].slice(0, 5)
        : (state.recentlyClosed || [])
      const tabs = { ...state.tabs }
      delete tabs[action.key]
      const tabOrder = state.tabOrder.filter(k => k !== action.key)
      const tabGroupAssign = { ...state.tabGroupAssign }
      delete tabGroupAssign[action.key]
      // Limpa portSuggestions e tagSuggest da aba fechada para não vazar em outra
      const portSuggestions = { ...(state.portSuggestions || {}) }
      delete portSuggestions[action.key]
      const tagSuggest = state.tagSuggest?.key === action.key ? null : state.tagSuggest
      return { ...state, tabs, tabOrder, tabGroupAssign, recentlyClosed, portSuggestions, tagSuggest }
    }

    case 'SET_CLOSED_TABS':
      return { ...state, closedTabs: Array.isArray(action.items) ? action.items : [] }

    case 'CLEAR_RECENTLY_CLOSED':
      return { ...state, recentlyClosed: (state.recentlyClosed || []).filter(r => r.key !== action.key) }

    case 'SET_AUTO':
      return { ...state, autoOn: action.on, ...(action.level ? { autoLevel: action.level } : {}) }

    case 'SET_PLAN': {
      // Atualiza planOn dentro da aba específica
      const tab = state.tabs[action.key]
      if (!tab) return state
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, planOn: action.on } } }
    }

    case 'TERM_SET': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const slot = action.slot || 'main'
      const terms = { ...(tab.terms || {}), [slot]: { lines: action.output || [], running: !!action.running } }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, terms, termRunning: anyTermRunning(terms) } } }
    }

    case 'TERM_SLOT_CLOSE': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const terms = { ...(tab.terms || {}) }
      delete terms[action.slot]
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, terms, termRunning: anyTermRunning(terms) } } }
    }

    case 'PROJECT_NOTES_SET': {
      if (!action.npath) return state
      return {
        ...state,
        projectNotes: {
          ...state.projectNotes,
          [action.npath]: {
            notes: action.notes || '',
            shortcuts: action.shortcuts || [],
            pipeline_prompts: action.pipeline_prompts || state.projectNotes[action.npath]?.pipeline_prompts || {},
            project_context: action.project_context ?? state.projectNotes[action.npath]?.project_context ?? '',
            project_context_enabled: action.project_context_enabled ?? state.projectNotes[action.npath]?.project_context_enabled ?? true,
          },
        },
      }
    }

    case 'SET_USAGE':
      return { ...state, usageData: { ...state.usageData, ...action.data } }

    case 'SET_TOAST_KEY':
      return { ...state, toastKey: action.key }

    case 'SET_FLASH':
      return { ...state, flash: action.flash }

    case 'TAG_SUGGEST_DISMISS': {
      // Dispensa a sugestão atual e lembra para não repetir nesta sessão.
      const s = state.tagSuggest
      if (!s) return { ...state, tagSuggest: null }
      const tok = `${s.key}:${s.tag}`
      const dismissed = state.tagSuggestDismissed.includes(tok)
        ? state.tagSuggestDismissed
        : [...state.tagSuggestDismissed, tok]
      return { ...state, tagSuggest: null, tagSuggestDismissed: dismissed }
    }

    case 'TAG_SUGGEST_CLEAR':
      return state.tagSuggest ? { ...state, tagSuggest: null } : state

    case 'SHOW_USAGE':
      return { ...state, showUsage: true }

    case 'HIDE_USAGE':
      return { ...state, showUsage: false }

    case 'ADD_STAGED_FILE':
      return { ...state, stagedFiles: [...state.stagedFiles, action.file] }

    case 'UPDATE_STAGED_FILE':
      return {
        ...state,
        stagedFiles: state.stagedFiles.map(f =>
          f.id === action.id ? { ...f, ...action.patch } : f
        ),
      }

    case 'REMOVE_STAGED_FILE':
      return { ...state, stagedFiles: state.stagedFiles.filter(f => f.id !== action.id) }

    case 'CLEAR_STAGED_FILES':
      return { ...state, stagedFiles: [] }

    case 'HISTORY_PREPEND': {
      // Antepõe itens antigos (carregados via /api/history) sem duplicar (por id/seq). (BUG 1)
      const tab = state.tabs[action.key]
      if (!tab) return state
      const existing = tab.items || []
      const seen = new Set(existing.map(i => i.id || (i.type + '|' + i.ts + '|' + (i.seq ?? ''))))
      const fresh = (action.items || []).filter(i => !seen.has(i.id || (i.type + '|' + i.ts + '|' + (i.seq ?? ''))))
      return { ...state, tabs: { ...state.tabs, [action.key]: {
        ...tab, items: [...fresh, ...existing], historyHasMore: !!action.hasMore,
      } } }
    }

    case 'SET_PREFILL':
      return { ...state, prefillInput: action.text }

    case 'SET_DOWNLOAD_PATH':
      return { ...state, downloadPath: action.path ?? null }

    case 'ADD_PORT_CONFLICT':
      // Substitui se já existia conflito para essa key, senão adiciona
      return {
        ...state,
        portConflicts: [
          ...state.portConflicts.filter(c => c.key !== action.conflict.key),
          action.conflict,
        ],
      }

    case 'DISMISS_PORT_CONFLICT':
      return { ...state, portConflicts: state.portConflicts.filter(c => c.key !== action.key) }

    case 'SET_DISCONNECTED':
      return { ...state, sseDisconnected: action.value }

    case 'SET_TAB_DRAFT': {
      const tabDrafts = { ...state.tabDrafts, [action.key]: action.hasDraft }
      if (!action.hasDraft) delete tabDrafts[action.key]
      return { ...state, tabDrafts }
    }

    case 'UPDATE_TAB_PORTS': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, ports: action.ports } } }
    }

    case 'SUGGEST_PORTS':
      return { ...state, portSuggestions: { ...state.portSuggestions, [action.key]: action.ports } }

    case 'DISMISS_PORT_SUGGESTION': {
      const ps = { ...state.portSuggestions }
      delete ps[action.key]
      return { ...state, portSuggestions: ps }
    }

    case 'SET_THEME': {
      try { localStorage.setItem('theme', action.theme) } catch {}
      // Sincroniza com outros dispositivos (a menos que a mudança já veio do servidor)
      if (!action.fromServer) {
        api('/api/theme', { theme: action.theme }).catch(() => {})
      }
      return { ...state, theme: action.theme }
    }

    case 'TAB_REORDER':
      return { ...state, tabOrder: action.tabOrder }

    case 'SWITCH_TAB': {
      const key = action.key
      const tb = state.tabs[key]
      if (!tb) return state
      const updatedTab = { ...tb, unread: false, bgDone: null }
      const tabs = { ...state.tabs, [key]: updatedTab }
      const toastKey = state.toastKey === key ? null : state.toastKey
      // Auto-expandir grupo se aba ativa estava recolhida
      const assignedGroup = state.tabGroupAssign?.[key]
      const collapsedGroups = assignedGroup
        ? (state.collapsedGroups || []).filter(g => g !== assignedGroup)
        : (state.collapsedGroups || [])
      // SWITCH_TAB vem do picker ao escolher aba existente — cancela grupo pendente.
      const pendingNewGroupId = null
      return { ...state, tabs, activeKey: key, openingNew: false, toastKey, screen: 'chat', collapsedGroups, pendingNewGroupId }
    }

    // ── Grupos de abas ───────────────────────────────────────────────────
    case 'GROUP_CREATE': {
      const { groupId, name, tabKey } = action
      const color = GROUP_COLORS[Object.keys(state.tabGroups || {}).length % GROUP_COLORS.length]
      const tabGroups = { ...(state.tabGroups || {}), [groupId]: { id: groupId, name: name || 'Novo grupo', color } }
      const tabGroupOrder = [...(state.tabGroupOrder || []), groupId]
      const tabGroupAssign = tabKey
        ? { ...(state.tabGroupAssign || {}), [tabKey]: groupId }
        : { ...(state.tabGroupAssign || {}) }
      return { ...state, tabGroups, tabGroupOrder, tabGroupAssign }
    }

    case 'GROUP_RENAME': {
      const group = state.tabGroups?.[action.groupId]
      if (!group) return state
      return { ...state, tabGroups: { ...state.tabGroups, [action.groupId]: { ...group, name: action.name } } }
    }

    case 'GROUP_DELETE': {
      const tabGroups = { ...(state.tabGroups || {}) }
      delete tabGroups[action.groupId]
      const tabGroupOrder = (state.tabGroupOrder || []).filter(g => g !== action.groupId)
      const tabGroupAssign = { ...(state.tabGroupAssign || {}) }
      Object.keys(tabGroupAssign).forEach(k => {
        if (tabGroupAssign[k] === action.groupId) delete tabGroupAssign[k]
      })
      const collapsedGroups = (state.collapsedGroups || []).filter(g => g !== action.groupId)
      const removedGroups = [...new Set([...(state.removedGroups || []), action.groupId])].slice(-200)
      return { ...state, tabGroups, tabGroupOrder, tabGroupAssign, collapsedGroups, removedGroups }
    }

    case 'SET_PENDING_NEW_GROUP':
      return { ...state, pendingNewGroupId: action.groupId }

    case 'GROUP_SET_COLOR': {
      const group = state.tabGroups?.[action.groupId]
      if (!group) return state
      return { ...state, tabGroups: { ...state.tabGroups, [action.groupId]: { ...group, color: action.color } } }
    }

    case 'GROUP_REORDER':
      return { ...state, tabGroupOrder: action.tabGroupOrder }

    case 'GROUP_ASSIGN_TAB': {
      const tabGroupAssign = { ...(state.tabGroupAssign || {}) }
      if (action.groupId) {
        tabGroupAssign[action.tabKey] = action.groupId
      } else {
        delete tabGroupAssign[action.tabKey]
      }
      return { ...state, tabGroupAssign }
    }

    case 'GROUP_TOGGLE_COLLAPSE': {
      const isCollapsed = (state.collapsedGroups || []).includes(action.groupId)
      // Não recolher se a aba ativa pertence ao grupo
      if (!isCollapsed) {
        const hasActive = Object.entries(state.tabGroupAssign || {})
          .some(([k, g]) => g === action.groupId && k === state.activeKey)
        if (hasActive) return state
      }
      const collapsedGroups = isCollapsed
        ? (state.collapsedGroups || []).filter(g => g !== action.groupId)
        : [...(state.collapsedGroups || []), action.groupId]
      return { ...state, collapsedGroups }
    }

    case 'TOGGLE_GROUP_TAG_FILTER': {
      const { groupId, tag } = action
      if (!groupId || !tag) return state
      const tagFilters = { ...(state.tagFilters || {}) }
      const cur = tagFilters[groupId] || []
      const next = cur.includes(tag) ? cur.filter(t => t !== tag) : [...cur, tag]
      if (next.length) tagFilters[groupId] = next
      else delete tagFilters[groupId]
      return { ...state, tagFilters }
    }

    case 'CLEAR_GROUP_TAG_FILTERS': {
      if (!action.groupId || !(state.tagFilters || {})[action.groupId]) return state
      const tagFilters = { ...(state.tagFilters || {}) }
      delete tagFilters[action.groupId]
      return { ...state, tagFilters }
    }

    case 'HANDLE_HELLO': {
      const { m } = action
      const incoming = {}
      const newTabs = { ...state.tabs }
      const newTabOrder = [...state.tabOrder]

      ;(m.tabs || []).forEach(t => {
        if (!newTabs[t.key]) {
          newTabs[t.key] = { key: t.key, path: '', name: '', items: [], busy: false, weburl: null, ports: [], permId: null, permName: '', permSummary: '', unread: false, currentTool: null, sessionFiles: [], pipeline: defaultPipeline(), terms: {}, termRunning: false, browserOpen: false, browserUrl: '' }
          if (!newTabOrder.includes(t.key)) newTabOrder.push(t.key)
        }
        const resolvedBackend = t.backend || m.backend || state.backend || 'claude'
        const resolvedModel = t.model || (resolvedBackend === 'antigravity'
          ? (t.gemini_model || m.gemini_model || state.geminiModel)
          : resolvedBackend === 'codex'
            ? (m.codex_model || state.codexModel || 'Codex')
            : (t.claude_model || m.claude_model || state.claudeModel))
        // Restaura pipeline: usa o do servidor se o local estiver inativo
        // P55: com a Linha de Produção desligada, aba antiga em pipeline abre como chat normal
        const localPipeline = (PIPELINE_ENABLED && newTabs[t.key].pipeline) || defaultPipeline()
        const serverPipeline = PIPELINE_ENABLED && t.pipeline && t.pipeline.active
          ? { ...t.pipeline, _source: 'server', _restored: true }
          : null
        const restoredPipeline = localPipeline.active ? localPipeline : (serverPipeline || localPipeline)
        newTabs[t.key] = { ...newTabs[t.key], missing: !!t.missing, missingPath: t.missing_path || '', path: t.path, name: t.name, items: t.items || [], busy: !!t.busy, weburl: t.weburl || null, ports: t.ports || [], planOn: !!t.plan, pipeline: restoredPipeline, model: resolvedModel, actualModel: t.claude_actual_model || null, actualModelConfirmed: !!t.claude_actual_confirmed, backend: resolvedBackend, queue: Array.isArray(t.queue) ? t.queue : (newTabs[t.key].queue || []), queueVersion: t.queue_version || 0, queueHeld: t.queue_held || null, firstUser: t.first_user || null, edits: t.edits || [], historyHasMore: !!t.history_has_more, terms: { ...(newTabs[t.key].terms || {}), main: { lines: t.term || (newTabs[t.key].terms?.main?.lines) || [], running: !!t.term_running } }, termRunning: !!t.term_running }
        incoming[t.key] = true
      })

      // remove abas que o servidor não conhece mais
      Object.keys(newTabs).forEach(k => {
        if (!incoming[k]) {
          delete newTabs[k]
          const idx = newTabOrder.indexOf(k)
          if (idx !== -1) newTabOrder.splice(idx, 1)
        }
      })

      // garante que abas do servidor estejam em tabOrder
      ;(m.tabs || []).forEach(t => {
        if (!newTabOrder.includes(t.key)) newTabOrder.push(t.key)
      })
      // P61: chaves que sobraram só na ordem (localStorage antigo, evento atrasado) não viram aba fantasma
      const prunedTabOrder = pruneTabOrder(newTabOrder, newTabs)

      const usageData = {
        ...state.usageData,
        session_usd: m.session_usd || 0,
        total_usd: m.total_usd || 0,
        by_project: m.by_project || {},
        by_day: m.by_day || {},
      }

      // Grupos: o servidor é SEMPRE a fonte de verdade (P57), inclusive quando está vazio:
      // nunca se reaproveita estado local nem se cria grupo sozinho.
      const srv = m.groups || {}
      const baseGroups = srv.groups || {}
      const baseAssign = srv.assign || {}
      const baseOrder = srv.order || []
      const baseCollapsed = srv.collapsed || []

      // Limpar assigns de tabs removidas E de grupos que não existem mais.
      const validKeys = new Set(Object.keys(newTabs))
      const cleanAssign = {}
      Object.entries(baseAssign).forEach(([k, g]) => {
        if (validKeys.has(k) && baseGroups[g]) cleanAssign[k] = g
      })
      // Remove do order grupos que não existem (consistência).
      const cleanGroupOrder = (baseOrder || []).filter(gid => baseGroups[gid])

      // Ordem das abas: aplica a ordem do servidor (se houver), mantendo só abas
      // válidas e anexando as que faltarem no fim.
      const srvTabOrder = srv.tab_order || []
      let orderedTabOrder = prunedTabOrder
      if (srvTabOrder.length) {
        const inSrv = srvTabOrder.filter(k => validKeys.has(k))
        const rest = prunedTabOrder.filter(k => !inSrv.includes(k))
        orderedTabOrder = [...inSrv, ...rest]
      }

      // Aba ativa: prefere a local se válida (não "rouba" o foco na reconexão);
      // só usa a do servidor quando este dispositivo ainda não tem aba ativa —
      // restaurando o contexto ao abrir num dispositivo novo.
      const srvActive = validKeys.has(state.activeKey)
        ? state.activeKey
        : (srv.active_key && validKeys.has(srv.active_key)
            ? srv.active_key
            : state.activeKey)

      // Tags de status: servidor é a fonte de verdade. Limpa abas removidas.
      const cleanTags = {}
      Object.entries(m.tags || {}).forEach(([k, t]) => {
        if (validKeys.has(k)) cleanTags[k] = t
      })

      // Rascunhos do servidor: restaura o que estava sendo digitado em cada aba
      const tabServerDrafts = { ...state.tabServerDrafts }
      ;(m.tabs || []).forEach(t => {
        if (t.draft) tabServerDrafts[t.key] = t.draft
        else delete tabServerDrafts[t.key]
      })

      return {
        ...state,
        tabs: newTabs,
        tabOrder: orderedTabOrder,
        activeKey: srvActive,
        autoOn: !!m.auto,
        autoLevel: m.auto_level || state.autoLevel,
        backend: m.backend || state.backend,
        claudeModel: m.claude_model || state.claudeModel,
        codexModel: m.codex_model || state.codexModel,
        geminiModel: m.gemini_model || state.geminiModel,
        usageData,
        tabGroups: baseGroups,
        tabGroupOrder: cleanGroupOrder,
        collapsedGroups: baseCollapsed,
        tabGroupAssign: cleanAssign,
        _groupsSource: 'server',
        tabTags: cleanTags,
        tabServerDrafts,
        tsIp: m.ts_ip || state.tsIp || null,
        lanIp: m.lan_ip || state.lanIp || null,
        contexts: m.contexts && typeof m.contexts === 'object'
          ? { global: m.contexts.global || [], projects: m.contexts.projects || {}, sessions: m.session_contexts || {} }
          : state.contexts,
      }
    }

    case 'SYNC_GROUPS': {
      // Recebido do servidor via broadcast (outro dispositivo alterou a organização).
      const g = action.groups || {}
      const groups = g.groups || {}
      const validKeys = new Set(Object.keys(state.tabs || {}))
      const cleanAssign = {}
      Object.entries(g.assign || {}).forEach(([k, gid]) => {
        if (validKeys.has(k) && groups[gid]) cleanAssign[k] = gid
      })
      // Ordem das abas ao vivo (mantém abas válidas + anexa as faltantes).
      const srvTabOrder = (g.tab_order || []).filter(k => validKeys.has(k))
      const rest = (state.tabOrder || []).filter(k => !srvTabOrder.includes(k))
      const tabOrder = srvTabOrder.length ? [...srvTabOrder, ...rest] : state.tabOrder
      // NOTA: não sincronizamos a aba ativa ao vivo para não "roubar" o foco entre
      // dispositivos; ela só é restaurada no boot (HANDLE_HELLO).
      return {
        ...state,
        tabGroups: groups,
        tabGroupOrder: (g.order || []).filter(gid => groups[gid]),
        collapsedGroups: g.collapsed || [],
        tabGroupAssign: cleanAssign,
        tabOrder,
        _groupsSource: 'server',
      }
    }

    case 'SET_GEMINI_MODEL':
      return { ...state, geminiModel: action.model }

    case 'SET_TAB_MODEL': {
      const tb = state.tabs[action.key]
      if (!tb) return state
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tb, model: action.model, modelUnavailable: null } } }
    }

    case 'DISMISS_MODEL_UNAVAILABLE': {
      const tb = state.tabs[action.key]
      if (!tb) return state
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tb, modelUnavailable: null } } }
    }

    case 'SET_PIPELINE_PENDING':
      if (!PIPELINE_ENABLED) return state
      return { ...state, pipelinePending: action.value }

    case 'SET_PIPELINE_SUMMARY_FIRST':
      return { ...state, pipelineSummaryFirst: action.value }

    case 'PIPELINE_CLEAR_SUMMARY_FIRST': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const pipeline = { ...tab.pipeline, summaryFirst: false }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'PIPELINE_SET_STAGE': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const prev = tab.pipeline?.stage
      const stagesCompleted = prev && prev !== action.stage
        ? [...new Set([...(tab.pipeline?.stagesCompleted || []), prev])]
        : (tab.pipeline?.stagesCompleted || [])
      const pipeline = { ...tab.pipeline, stage: action.stage, awaitingAdvance: false, stagesCompleted, _source: 'local' }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'PIPELINE_SET_TASK': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const pipeline = { ...tab.pipeline, task: action.task, _source: 'local' }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'PIPELINE_RESUME_ACKNOWLEDGED': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const pipeline = { ...tab.pipeline, _restored: false }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'PIPELINE_SET_AWAITING': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const pipeline = { ...tab.pipeline, awaitingAdvance: action.value, _source: 'local' }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'PIPELINE_SET_SUGGESTIONS': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const pipeline = { ...tab.pipeline, suggestions: action.suggestions, _source: 'local' }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'PIPELINE_TOGGLE_SUGGESTION': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const suggestions = (tab.pipeline?.suggestions || []).map(s =>
        s.id === action.id ? { ...s, selected: !s.selected } : s
      )
      const pipeline = { ...tab.pipeline, suggestions, _source: 'local' }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'PIPELINE_REORDER_SUGGESTION': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const suggestions = [...(tab.pipeline?.suggestions || [])]
      const idx = suggestions.findIndex(s => s.id === action.id)
      if (idx < 0) return state
      const newIdx = action.direction === 'up' ? idx - 1 : idx + 1
      if (newIdx < 0 || newIdx >= suggestions.length) return state
      ;[suggestions[idx], suggestions[newIdx]] = [suggestions[newIdx], suggestions[idx]]
      const pipeline = { ...tab.pipeline, suggestions, _source: 'local' }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'PIPELINE_EXIT': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const pipeline = { ...defaultPipeline(), _source: 'local' }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'PIPELINE_ACTIVATE': {
      if (!PIPELINE_ENABLED) return state
      const tab = state.tabs[action.key]
      if (!tab) return state
      const pipeline = {
        active: true, stage: 'criando_plano',
        suggestions: [], awaitingAdvance: false,
        summaryFirst: false, kickoffDone: false,
        startedAt: Date.now(), stagesCompleted: [],
        task: '', _source: 'local',
      }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'BROWSER_TOGGLE': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, browserOpen: !tab.browserOpen } } }
    }

    case 'BROWSER_URL': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, browserUrl: action.url } } }
    }

    case 'PIPELINE_KICKOFF_DONE': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const pipeline = { ...tab.pipeline, kickoffDone: true, _source: 'local' }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'PIPELINE_SYNC': {
      // Recebido via broadcast do servidor (outro dispositivo alterou o pipeline)
      const tab = state.tabs[action.key]
      if (!tab) return state
      const incoming = PIPELINE_ENABLED ? action.pipeline : null
      const localSuggestions = tab.pipeline?.suggestions || []
      // Se o outro dispositivo já fez kickoff, não perguntar de novo neste dispositivo
      // Preserva sugestões locais se o servidor ainda não as persistiu
      const pipeline = incoming && incoming.active
        ? {
            ...incoming,
            kickoffDone: incoming.kickoffDone ?? true,
            suggestions: incoming.suggestions?.length ? incoming.suggestions : localSuggestions,
            _source: 'server',
          }
        : { ...defaultPipeline(), _source: 'server' }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'HANDLE_EVENT': {
      const { m } = action
      if (m.type === 'quick_prompts') return { ...state, quickPrompts: m.cards || [] }
      if (m.type === 'auto') return { ...state, autoOn: !!m.on, ...(m.level ? { autoLevel: m.level } : {}) }
      if (m.type === 'theme') {
        // Tema mudado em outro dispositivo — aplica localmente sem rebroadcast
        try { localStorage.setItem('theme', m.theme) } catch {}
        return { ...state, theme: m.theme }
      }
      if (m.type === 'plan') {
        const tab = state.tabs[m.key]
        if (!tab) return state
        const next = { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, planOn: !!m.on } } }
        // Entrou em modo de planejamento → sugere status "Planejando".
        if (m.on) {
          const sug = proposeTag(next, m.key, 'planejando')
          if (sug) next.tagSuggest = sug
        }
        return next
      }
      if (m.type === 'pipeline') {
        return _reducer(state, { type: 'PIPELINE_SYNC', key: m.key, pipeline: m.pipeline })
      }
      if (m.type === 'usage') return { ...state, usageData: { ...state.usageData, ...m } }
      if (m.type === 'model_changed') return { ...state, geminiModel: m.model }
      if (m.type === 'tab_model_changed') {
        const tab = state.tabs[m.key]
        if (!tab) return state
        return { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, model: m.model, modelUnavailable: null } } }
      }
      if (m.type === 'model_unavailable') {
        // P33: modelo aposentado/sem acesso — a aba mostra o aviso com os botões de troca
        const tab = state.tabs[m.key]
        if (!tab) return state
        return { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, modelUnavailable: m } } }
      }
      if (m.type === 'bg_tasks') {
        const tab = state.tabs[m.key]
        if (!tab) return state
        return { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, bgTasks: m.tasks || [], bgWaiting: m.waiting || null, bgHolding: m.holding || [] } } }
      }
      if (m.type === 'bg_task') {
        const tab = state.tabs[m.key]
        if (!tab || !m.task) return state
        const list = tab.bgTasks || []
        const has = list.some(t => t.id === m.task.id)
        const bgTasks = has ? list.map(t => (t.id === m.task.id ? m.task : t)) : [...list, m.task]
        // P39: terminou numa aba que não está aberta -> ponto de aviso (verde/vermelho) até abri-la
        const ended = m.action === 'end' && m.task.status !== 'running'
        const bgDone = ended && m.key !== state.activeKey ? mergeDone(tab.bgDone, doneKind(m.task)) : tab.bgDone
        return { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, bgTasks, bgDone } } }
      }
      if (m.type === 'tab_project_name') {
        const tab = state.tabs[m.key]
        if (!tab) return state
        return { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, projectName: m.project_name || '', folderName: m.folder_name || tab.folderName, projectRenamed: !!m.project_renamed } } }
      }
      if (m.type === 'tab_missing') {
        const tab = state.tabs[m.key]
        if (!tab) return state
        return { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, missing: !!m.missing, missingPath: m.missing_path || '' } } }
      }
      if (m.type === 'tab_suspended') {
        const tab = state.tabs[m.key]
        if (!tab) return state
        return { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, suspended: !!m.suspended, starting: !!m.starting } } }
      }
      if (m.type === 'tab_avoid_bg') {
        const tab = state.tabs[m.key]
        if (!tab) return state
        return { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, avoidBg: !!m.effective } } }
      }
      if (m.type === 'queue') {
        // Fila sincronizada entre dispositivos (BUG 2)
        const tab = state.tabs[m.key]
        if (!tab) return state
        return { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, queue: Array.isArray(m.queue) ? m.queue : [], queueVersion: m.version || 0, queueHeld: m.held || null } } }
      }
      if (m.type === 'tab_actual_model') {
        // Modelo REAL reportado pela sessão (evento init/result do SDK).
        const tab = state.tabs[m.key]
        if (!tab) return state
        return { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, actualModel: m.model, actualModelConfirmed: m.confirmed !== undefined ? !!m.confirmed : true } } }
      }
      if (m.type === 'provider_changed') {
        const tab = state.tabs[m.key]
        if (!tab) return state
        return { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, backend: m.provider, model: m.model } } }
      }
      if (m.type === 'rename') {
        const tab = state.tabs[m.key]
        if (!tab) return state
        return { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, name: m.name } } }
      }
      if (m.type === 'tag') {
        const tabTags = { ...state.tabTags }
        if (m.tag) tabTags[m.key] = m.tag
        else delete tabTags[m.key]
        // Se o status sugerido acabou de ser aplicado, remove a sugestão.
        const tagSuggest = (state.tagSuggest && state.tagSuggest.key === m.key)
          ? null : state.tagSuggest
        return { ...state, tabTags, tagSuggest }
      }

      if (m.type === 'term') {
        const slot = m.slot || 'main'
        const entry = { stream: m.stream, text: m.text, ts: m.ts || Date.now() }
        let newTabs = { ...state.tabs }
        let changed = false
        for (const [tabKey, tab] of Object.entries(newTabs)) {
          if (getPathFromKey(tabKey) !== m.key) continue
          const prev = (tab.terms && tab.terms[slot]) || { lines: [], running: false }
          let lines = prev.lines
          if (m.replace && lines.length) {
            lines = [...lines.slice(0, -1), entry]
          } else {
            lines = [...lines, entry]
            if (lines.length > 500) lines = lines.slice(lines.length - 500)
          }
          const terms = { ...(tab.terms || {}), [slot]: { ...prev, lines } }
          newTabs[tabKey] = { ...tab, terms }
          changed = true
        }
        return changed ? { ...state, tabs: newTabs } : state
      }
      if (m.type === 'term_running') {
        const slot = m.slot || 'main'
        let newTabs = { ...state.tabs }
        let changed = false
        let shouldNotify = false
        let notifyName = ''
        for (const [tabKey, tab] of Object.entries(newTabs)) {
          if (getPathFromKey(tabKey) !== m.key) continue
          const prev = (tab.terms && tab.terms[slot]) || { lines: [], running: false }
          // Processo acabou (true→false) e o usuário NÃO está na tela do terminal
          if (prev.running && !m.running && state.screen !== 'terminal') {
            shouldNotify = true
            notifyName = tab.name || m.key.split(/[/\\]/).pop() || 'projeto'
          }
          const terms = { ...(tab.terms || {}), [slot]: { ...prev, running: !!m.running } }
          newTabs[tabKey] = { ...tab, terms, termRunning: anyTermRunning(terms) }
          changed = true
        }
        if (!changed) return state
        const newState = { ...state, tabs: newTabs }
        if (shouldNotify) {
          const slotLabel = slot === 'main' ? '' : ` (${slot})`
          newState.flash = { text: `Terminal${slotLabel} de "${notifyName}" terminou`, kind: 'info', duration: 6000 }
        }
        return newState
      }
      if (m.type === 'term_clear') {
        const slot = m.slot || 'main'
        let newTabs = { ...state.tabs }
        let changed = false
        for (const [tabKey, tab] of Object.entries(newTabs)) {
          if (getPathFromKey(tabKey) !== m.key) continue
          const prev = (tab.terms && tab.terms[slot]) || { lines: [], running: false }
          const terms = { ...(tab.terms || {}), [slot]: { ...prev, lines: [] } }
          newTabs[tabKey] = { ...tab, terms }
          changed = true
        }
        return changed ? { ...state, tabs: newTabs } : state
      }
      if (m.type === 'term_slot_close') {
        const slot = m.slot || 'main'
        let newTabs = { ...state.tabs }
        let changed = false
        for (const [tabKey, tab] of Object.entries(newTabs)) {
          if (getPathFromKey(tabKey) !== m.key) continue
          if (!tab.terms || !tab.terms[slot]) continue
          const terms = { ...tab.terms }
          delete terms[slot]
          newTabs[tabKey] = { ...tab, terms, termRunning: anyTermRunning(terms) }
          changed = true
        }
        return changed ? { ...state, tabs: newTabs } : state
      }
      if (m.type === 'contexts') {
        return {
          ...state,
          contexts: {
            global:   Array.isArray(m.global)   ? m.global   : state.contexts.global,
            projects: m.projects && typeof m.projects === 'object' ? m.projects : state.contexts.projects,
            sessions: m.sessions && typeof m.sessions === 'object' ? m.sessions : state.contexts.sessions,
          },
        }
      }
      if (m.type === 'project_notes') {
        if (!m.path) return state
        return {
          ...state,
          projectNotes: {
            ...state.projectNotes,
            [m.path]: {
              notes: m.notes || '',
              shortcuts: m.shortcuts || [],
              pipeline_prompts: m.pipeline_prompts || state.projectNotes[m.path]?.pipeline_prompts || {},
              project_context: m.project_context ?? state.projectNotes[m.path]?.project_context ?? '',
              project_context_enabled: m.project_context_enabled ?? state.projectNotes[m.path]?.project_context_enabled ?? true,
            },
          },
        }
      }

      const key = m.key
      if (!key) return state
      // P61: evento de aba que o servidor não listou (resto de aba fechada, evento atrasado) não cria aba
      if (!state.tabs[key] && !canCreateTabFromEvent(m.type)) return state

      const existingTab = state.tabs[key] || { key, path: '', name: '', items: [], busy: false, weburl: null, ports: [], permId: null, permName: '', permSummary: '', unread: false, currentTool: null, sessionFiles: [], pipeline: defaultPipeline(), terms: {}, termRunning: false, browserOpen: false, browserUrl: '' }
      let newTabs = { ...state.tabs }
      let newTabOrder = [...state.tabOrder]
      if (!newTabs[key]) newTabOrder = [...newTabOrder, key]

      let newState = { ...state, tabs: newTabs, tabOrder: newTabOrder }
      let toastKey = state.toastKey

      if (m.type === 'ports_updated') {
        const tab = state.tabs[key]
        if (!tab) return state
        return { ...state, tabs: { ...state.tabs, [key]: { ...tab, ports: m.ports || [] } } }
      }

      switch (m.type) {
        case 'load': {
          // planOn: usa o valor vindo do servidor se presente, senão preserva o estado local
          const planOn = m.plan !== undefined ? !!m.plan : (existingTab.planOn ?? false)
          // pipeline: preserva estado client-side; se pipelinePending, inicializa pipeline ativo
          let pipeline = existingTab.pipeline || defaultPipeline()
          let pipelinePending = state.pipelinePending
          let pipelineSummaryFirst = state.pipelineSummaryFirst
          if (state.pipelinePending) {
            pipeline = { active: true, stage: 'criando_plano', suggestions: [], awaitingAdvance: false, summaryFirst: state.pipelineSummaryFirst, kickoffDone: false, startedAt: Date.now(), stagesCompleted: [], task: '', _source: 'local' }
            pipelinePending = false
            pipelineSummaryFirst = false
          }
          // Reconstrói items incluindo agent_block para agentes persistidos
          let loadItems = m.items || []
          const loadAgents = m.agents || {}
          if (Object.keys(loadAgents).length > 0) {
            // Injeta agent_block no final do histórico para cada agente não presente
            const existingAgentIds = new Set(loadItems.filter(i => i.type === 'agent_block').map(i => i.agent_id))
            const agentItems = Object.entries(loadAgents)
              .filter(([id]) => !existingAgentIds.has(id))
              .map(([id, a]) => ({ type: 'agent_block', agent_id: id, label: a.label }))
            if (agentItems.length > 0) loadItems = [...loadItems, ...agentItems]
          }
          // Reconstrói tab.agents a partir dos dados do servidor
          const restoredAgents = Object.fromEntries(
            Object.entries(loadAgents).map(([id, a]) => [id, { label: a.label, status: a.status, items: [], tool_count: a.tool_count, file_count: a.file_count, error: a.error }])
          )
          const updated = { ...existingTab, missing: !!m.missing, missingPath: m.missing_path || '', path: m.path || existingTab.path, name: m.name || existingTab.name, items: loadItems, busy: !!m.busy, weburl: m.weburl || null, ports: m.ports || existingTab.ports || [], planOn, backend: m.backend || existingTab.backend || state.backend || 'claude', model: m.model || existingTab.model, actualModel: m.claude_actual_model || existingTab.actualModel || null, actualModelConfirmed: m.claude_actual_confirmed !== undefined ? !!m.claude_actual_confirmed : (existingTab.actualModelConfirmed || false), sessionFiles: [], currentTool: null, projectQuickPrompts: m.project_quick_prompts || [], edits: m.edits || [], pipeline, firstMessage: m.first_message || existingTab.firstMessage || null, queue: Array.isArray(m.queue) ? m.queue : (existingTab.queue || []), queueHeld: m.queue_held || null, firstUser: m.first_user || existingTab.firstUser || null, avoidBg: m.avoid_bg !== undefined ? !!m.avoid_bg : !!existingTab.avoidBg, suspended: !!m.suspended, projectName: m.project_name || '', folderName: m.folder_name || existingTab.folderName || '', projectRenamed: !!m.project_renamed, historyHasMore: m.history_has_more !== undefined ? !!m.history_has_more : (existingTab.historyHasMore || false), terms: { ...(existingTab.terms || {}), main: { lines: m.term || existingTab.terms?.main?.lines || [], running: m.term_running !== undefined ? !!m.term_running : !!(existingTab.terms?.main?.running) } }, termRunning: m.term_running !== undefined ? !!m.term_running : (existingTab.termRunning || false), agents: Object.keys(restoredAgents).length > 0 ? restoredAgents : (existingTab.agents || {}) }
          newTabs[key] = updated
          let activeKey = state.activeKey
          let screen = state.screen
          let openingNew = state.openingNew
          if (state.openingNew || !state.activeKey || key === state.activeKey) {
            activeKey = key
            const updatedTab2 = { ...updated, unread: false }
            newTabs[key] = updatedTab2
            // P10.1.25: a tela inicial escolhida na abertura (Home/Brain) não é trocada pelo chat quando as abas chegam
            const bootKeep = state.bootHold && !state.openingNew && (state.screen === 'home' || state.screen === 'obrain')
            if (!(state.holdScreen && state.screen === 'obrain') && !bootKeep) screen = 'chat'
            openingNew = false
          }
          let pendingNewGroupId = state.pendingNewGroupId || null
          let tabGroupAssign2 = state.tabGroupAssign || {}
          if (state.openingNew && state.pendingNewGroupId && key) {
            tabGroupAssign2 = { ...tabGroupAssign2, [key]: state.pendingNewGroupId }
            pendingNewGroupId = null
          }
          return { ...newState, tabs: newTabs, activeKey, screen, openingNew, pipelinePending, pipelineSummaryFirst, pendingNewGroupId, tabGroupAssign: tabGroupAssign2 }
        }

        case 'closed': {
          // Limpa draft e fila do localStorage ao fechar a aba
          try { localStorage.removeItem(`draft_${key}`) } catch {}
          try { localStorage.removeItem(`queue_${key}`) } catch {}
          const tabs2 = { ...newTabs }
          delete tabs2[key]
          const tabOrder2 = newTabOrder.filter(k => k !== key)
          // Limpa assign de grupo da aba fechada
          const tabGroupAssign2 = { ...(state.tabGroupAssign || {}) }
          delete tabGroupAssign2[key]
          let activeKey = state.activeKey
          let screen = state.screen
          if (toastKey === key) toastKey = null
          if (state.activeKey === key) {
            activeKey = null
            if (tabOrder2.length) {
              // Preferir a aba mais recente do MESMO grupo da aba fechada;
              // senão, a mais recente "Sem grupo"; senão, a mais recente qualquer.
              const closedGroup = (state.tabGroupAssign || {})[key] || null
              const recentFirst = [...tabOrder2].reverse()
              activeKey =
                recentFirst.find(k => (tabGroupAssign2[k] || null) === closedGroup) ||
                recentFirst.find(k => !tabGroupAssign2[k]) ||
                recentFirst[0]
              const tb0 = tabs2[activeKey]
              if (tb0) tabs2[activeKey] = { ...tb0, unread: false, bgDone: null }
              screen = 'chat'
            } else {
              screen = 'picker'
            }
            if (state.screen === 'obrain') screen = 'obrain'   // P10.1.40: fechar pela lista do Brain não troca de tela
          }
          return { ...newState, tabs: tabs2, tabOrder: tabOrder2, activeKey, screen, toastKey, tabGroupAssign: tabGroupAssign2 }
        }

        case 'permission': {
          const updated = { ...existingTab, permId: m.id, permName: m.name, permSummary: m.summary }
          if (key !== state.activeKey) {
            updated.unread = true
            toastKey = key
          }
          newTabs[key] = updated
          return { ...newState, tabs: newTabs, toastKey }
        }

        case 'busy': {
          let items = existingTab.items
          if (m.busy) {
            // Marca processos em background como resolvidos quando Claude começa a responder
            items = items.map(it =>
              it.type === 'bg_process' && !it.resolved ? { ...it, resolved: true } : it
            )
          }
          if (!m.busy) {
            // Resumo automático ao fim da tarefa
            const lastUserIdx = [...items].reduceRight((found, it, i) => found === -1 && it.type === MSG_TYPE.USER ? i : found, -1)
            const sinceUser = lastUserIdx >= 0 ? items.slice(lastUserIdx + 1) : items
            const toolItems = sinceUser.filter(it => it.type === MSG_TYPE.TOOL)
            const files = [...new Set(toolItems.filter(it => it.file_path).map(it => it.file_path.replace(/\\/g, '/').split('/').pop()))]
            const parts = []
            if (toolItems.length > 0) parts.push(`${toolItems.length} op.`)
            if (files.length > 0) parts.push(`${files.slice(0, 3).join(', ')}${files.length > 3 ? ` +${files.length - 3}` : ''}`)
            // '~' marca custo ESTIMADO (SDK não retornou total_cost_usd). (#2)
            if (m.cost) parts.push((m.cost_estimated ? '~$' : '$') + Number(m.cost).toFixed(4))
            const summaryText = parts.length > 0 ? `${parts.join(' · ')}` : null
            if (summaryText) items = [...items, { type: MSG_TYPE.SYS, text: summaryText }]
          }
          let pipeline = existingTab.pipeline || defaultPipeline()
          // Quando Claude termina e pipeline está ativo, sinalizar que pode avançar
          if (!m.busy && pipeline.active && pipeline.stage !== 'finalizado' && !pipeline.awaitingAdvance) {
            pipeline = { ...pipeline, awaitingAdvance: true }
          }
          const costEstimated = !m.busy ? (m.cost_estimated !== undefined ? !!m.cost_estimated : existingTab.costEstimated) : existingTab.costEstimated
          const updated = { ...existingTab, busy: !!m.busy, items, currentTool: m.busy ? existingTab.currentTool : null, pipeline, costEstimated }
          newTabs[key] = updated
          return { ...newState, tabs: newTabs }
        }

        case 'bg_process': {
          const bgItem = { type: 'bg_process', cmd: m.cmd || '', resolved: false }
          const items = [...existingTab.items, bgItem]
          newTabs[key] = { ...existingTab, items }
          return { ...newState, tabs: newTabs }
        }

        case 'weburl': {
          const updated = {
            ...existingTab,
            weburl: m.url,
            // Pré-preenche o browserUrl se ainda não foi definido pelo usuário
            browserUrl: existingTab.browserUrl || m.url || '',
          }
          newTabs[key] = updated
          return { ...newState, tabs: newTabs }
        }

        case 'draft': {
          // Sincroniza rascunho entre dispositivos — InputBar reage a tabServerDrafts
          const tabServerDrafts = { ...state.tabServerDrafts }
          if (m.text) tabServerDrafts[key] = m.text
          else delete tabServerDrafts[key]
          return { ...newState, tabServerDrafts }
        }

        case 'agent_start': {
          // Cria entrada visual do agente em items + registro em tab.agents
          const agentItem = { type: 'agent_block', agent_id: m.agent_id, label: m.label }
          const items = [...existingTab.items, agentItem]
          const agents = {
            ...(existingTab.agents || {}),
            [m.agent_id]: { label: m.label, status: 'running', items: [] },
          }
          newTabs[key] = { ...existingTab, items, agents }
          return { ...newState, tabs: newTabs }
        }

        case 'agent_tool':
        case 'agent_text': {
          const agId = m.agent_id
          const prevAgents = existingTab.agents || {}
          const prevAgent = prevAgents[agId]
          if (!prevAgent) return state
          const agentItems = [...prevAgent.items, m]
          const agents = { ...prevAgents, [agId]: { ...prevAgent, items: agentItems } }
          newTabs[key] = { ...existingTab, agents }
          return { ...newState, tabs: newTabs }
        }

        case 'agent_done': {
          const agId = m.agent_id
          const prevAgents = existingTab.agents || {}
          const prevAgent = prevAgents[agId]
          if (!prevAgent) return state
          const status = m.error ? 'error' : 'done'
          const agents = { ...prevAgents, [agId]: {
            ...prevAgent, status, error: m.error || null,
            tool_count: m.tool_count ?? prevAgent.tool_count,
            file_count: m.file_count ?? prevAgent.file_count,
          }}
          newTabs[key] = { ...existingTab, agents }
          return { ...newState, tabs: newTabs }
        }

        case 'files_written': {
          // Arquivos escritos via Bash (>, tee, -o...) — adiciona ao painel da
          // sessão sem criar uma linha no chat.
          let sessionFiles = existingTab.sessionFiles || []
          for (const raw of (m.paths || [])) {
            const norm = String(raw).replace(/\\/g, '/')
            const fileName = norm.split('/').pop()
            const isPlan = /\/\.claude\/plans\//i.test(norm)
            if (!sessionFiles.some(f => f.path === norm)) {
              sessionFiles = [...sessionFiles, { name: fileName, path: norm, tool: 'Bash', isPlan }]
            }
          }
          newTabs[key] = { ...existingTab, sessionFiles }
          return { ...newState, tabs: newTabs }
        }

        default: {
          const items = [...existingTab.items, m]
          let unread = existingTab.unread
          if (key !== state.activeKey && m.type !== MSG_TYPE.SYS) unread = true
          // Rastreia ferramenta atual e arquivos criados na sessão
          let currentTool = existingTab.currentTool
          let sessionFiles = existingTab.sessionFiles || []
          let tagSuggest = newState.tagSuggest
          // Melhoria 5: detectar portas mencionadas pelo Claude em mensagens 'assistant'
          let portSuggestions = newState.portSuggestions || {}
          if (m.type === MSG_TYPE.ASSISTANT && m.text) {
            // PORT_DETECT_RE é compilada fora do reducer para não recompilar a cada mensagem
            PORT_DETECT_RE.lastIndex = 0  // reset do índice (flag /g é stateful)
            const found = new Set(
              [...m.text.matchAll(PORT_DETECT_RE)]
                .map(pm => parseInt(pm[1] || pm[2] || pm[3], 10))
                .filter(p => p && p > 0 && p < 65536)
            )
            if (found.size > 0) {
              const currentPorts = new Set(existingTab.ports || [])
              const newSuggestions = [...found].filter(p => !currentPorts.has(p))
              if (newSuggestions.length > 0) {
                portSuggestions = { ...portSuggestions, [key]: newSuggestions }
              }
            }
          }
          if (m.type === MSG_TYPE.TOOL) {
            currentTool = m.name
            if (m.file_path) {
              const norm = m.file_path.replace(/\\/g, '/')
              const fileName = norm.split('/').pop()
              const isPlan = /\/\.claude\/plans\//i.test(norm)
              const exists = sessionFiles.some(f => f.path === norm)
              if (!exists) sessionFiles = [...sessionFiles, { name: fileName, path: norm, tool: m.name, isPlan }]
              // Editou/criou arquivo de código (fora de .claude/plans) → sugere
              // avançar o status para "Implementando".
              if (!isPlan && /^(Edit|Write|MultiEdit|NotebookEdit)$/i.test(m.name || '')) {
                const sug = proposeTag(newState, key, 'implementando')
                if (sug) tagSuggest = sug
              }
            }
          }
          const updated = { ...existingTab, items, unread, currentTool, sessionFiles }
          newTabs[key] = updated
          return { ...newState, tabs: newTabs, tagSuggest, portSuggestions }
        }
      }
    }

    default:
      return state
  }
}

export const AppContext = createContext(null)

// P10.1.25: estado inicial com a tela de abertura conforme a preferência do usuário (links diretos e janelas secundárias ignoram a Home)
function initState(userId) {
  try {
    const screen = resolveStartScreen({
      pref: readStartPref(localStorage, userId), lastMode: readLastMode(localStorage, userId),
      search: location.search, hash: location.hash, secondary: IS_SECONDARY,
    })
    if (screen !== 'picker') return { ...initialState, screen, bootHold: true }
  } catch { /* sem localStorage/location */ }
  return initialState
}

export function AppProvider({ children }) {
  const userId = useAuthContext()?.user?.id
  const [state, dispatch] = useReducer(reducer, userId, initState)
  useEffect(() => {   // "Retomar onde parei": guarda o último modo usado (Home não conta)
    const m = modeOfScreen(state.screen)
    if (m !== 'home') writeLastMode(localStorage, userId, m)
  }, [state.screen, userId])

  // Persiste activeKey, tabOrder e grupos no localStorage
  // Limpeza única dos keys legados 'tab_auto_named_*' que foram criados pelo
  // antigo mecanismo de auto-nomeação (removido). Não causam problema, mas
  // acumulam no localStorage indefinidamente.
  useEffect(() => {
    try {
      Object.keys(localStorage)
        .filter(k => k.startsWith('tab_auto_named_'))
        .forEach(k => localStorage.removeItem(k))
    } catch {}
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    try { localStorage.setItem('activeKey', state.activeKey || '') } catch {}
  }, [state.activeKey])

  // P34: a aba ativa acorda o processo do Claude se ele estiver suspenso (ocioso/recém-reaberto)
  const activeLoaded = !!(state.activeKey && state.tabs[state.activeKey])
  useEffect(() => {
    if (!state.activeKey || !activeLoaded) return
    api('/api/tab/activate', { key: state.activeKey }, { noRetry: true, timeout: 60000 }).catch(() => {})
  }, [state.activeKey, activeLoaded])  // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    try { localStorage.setItem('tabOrder', JSON.stringify(state.tabOrder)) } catch {}
  }, [state.tabOrder])

  useEffect(() => {
    try { localStorage.setItem('fileTabs', JSON.stringify(state.fileTabs || {})) } catch {}
  }, [state.fileTabs])

  useEffect(() => {
    try { localStorage.setItem('tabGroups', JSON.stringify(state.tabGroups)) } catch {}
  }, [state.tabGroups])

  useEffect(() => {
    try { localStorage.setItem('tabGroupAssign', JSON.stringify(state.tabGroupAssign)) } catch {}
  }, [state.tabGroupAssign])

  useEffect(() => {
    try { localStorage.setItem('tabGroupOrder', JSON.stringify(state.tabGroupOrder)) } catch {}
  }, [state.tabGroupOrder])

  useEffect(() => {
    try { localStorage.setItem('collapsedGroups', JSON.stringify(state.collapsedGroups)) } catch {}
  }, [state.collapsedGroups])

  useEffect(() => {
    try { localStorage.setItem('tagFilters', JSON.stringify(state.tagFilters || {})) } catch {}
  }, [state.tagFilters])

  useEffect(() => {
    try { localStorage.setItem('recentlyClosed', JSON.stringify(state.recentlyClosed || [])) } catch {}
  }, [state.recentlyClosed])

  // Sincroniza pipeline da aba ativa com o servidor sempre que mudar localmente.
  // Debounce de 300ms para não disparar a cada keystroke.
  const pipelinePushTimer = useRef(null)
  useEffect(() => {
    const key = state.activeKey
    if (!key) return
    const pipeline = state.tabs[key]?.pipeline
    if (!pipeline || pipeline._source !== 'local') return
    if (pipelinePushTimer.current) clearTimeout(pipelinePushTimer.current)
    pipelinePushTimer.current = setTimeout(() => {
      // eslint-disable-next-line no-unused-vars
      const { _source: _s, ...pipelineToSend } = pipeline  // remove campo interno
      api('/api/pipeline', { key, pipeline: pipelineToSend }).catch(() => {})
    }, 300)
    return () => { if (pipelinePushTimer.current) clearTimeout(pipelinePushTimer.current) }
  }, [state.activeKey, state.tabs]) // eslint-disable-line react-hooks/exhaustive-deps

  // Sincroniza a organização (grupos + ordem das abas + aba ativa) com o servidor,
  // para o celular ver o que foi organizado no PC. Só empurra quando a última
  // alteração foi local ('_groupsSource'), evitando eco. Debounce de 300ms.
  //
  // IMPORTANTE: usamos refs para o payload e para a flag "dirty" para evitar
  // que o cleanup do useEffect cancele o timer quando _groupsSource flipa para
  // 'server' (e.g. ao reconectar SSE) — sem isso, a mudança se perdia.
  const groupPushTimer = useRef(null)
  const groupsPushDirty = useRef(false)
  const groupsPayloadRef = useRef(null)

  // Refs para valores que mudam com frequência (troca de aba) mas não devem
  // recriar buildGroupsPayload nem acionar o debounce de sincronização.
  const tabOrderRef = useRef(state.tabOrder)
  const activeKeyRef = useRef(state.activeKey)
  useEffect(() => { tabOrderRef.current = state.tabOrder }, [state.tabOrder])
  useEffect(() => { activeKeyRef.current = state.activeKey }, [state.activeKey])

  const buildGroupsPayload = useCallback(() => ({
    groups: state.tabGroups || {},
    assign: state.tabGroupAssign || {},
    order: state.tabGroupOrder || [],
    collapsed: state.collapsedGroups || [],
    removed: state.removedGroups || [],        // P57: apagados de propósito (idempotente no servidor)
    tab_order: tabOrderRef.current || [],      // lido via ref — não recria o callback
    active_key: activeKeyRef.current || null,  // lido via ref — não recria o callback
  }), [state.tabGroups, state.tabGroupAssign, state.tabGroupOrder, state.collapsedGroups, state.removedGroups])

  // Mantém o ref de payload sempre atualizado com o estado mais recente.
  useEffect(() => {
    groupsPayloadRef.current = buildGroupsPayload()
  }, [buildGroupsPayload])

  // Quando há mudança local, marca dirty e agenda push via debounce.
  // O timer lê do ref (não da closure) para ter sempre o payload mais recente,
  // e a flag dirty garante o push mesmo que _groupsSource tenha flipado.
  useEffect(() => {
    if (state._groupsSource !== 'local') return
    groupsPushDirty.current = true
    if (groupPushTimer.current) clearTimeout(groupPushTimer.current)
    groupPushTimer.current = setTimeout(() => {
      if (!groupsPushDirty.current) return
      groupsPushDirty.current = false
      api('/api/groups', groupsPayloadRef.current || buildGroupsPayload()).catch(() => {})
    }, 300)
    // Sem cleanup que cancele o timer: queremos que o push sempre aconteça.
  }, [state._groupsSource, buildGroupsPayload])

  // Garante o último estado ao fechar/ocultar a aba (sendBeacon não é cancelado
  // ao descarregar a página, ao contrário do fetch/debounce).
  useEffect(() => {
    function flush() {
      if (document.visibilityState !== 'hidden') return
      if (state._groupsSource !== 'local') return
      try {
        const url = '/api/groups?t=' + encodeURIComponent(T)
        const blob = new Blob([JSON.stringify(buildGroupsPayload())], { type: 'application/json' })
        navigator.sendBeacon?.(url, blob)
      } catch {}
    }
    document.addEventListener('visibilitychange', flush)
    return () => document.removeEventListener('visibilitychange', flush)
  }, [state._groupsSource, buildGroupsPayload])

  return (
    <AppContext.Provider value={{ state, dispatch }}>
      {children}
    </AppContext.Provider>
  )
}

export function useApp() {
  return useContext(AppContext)
}
