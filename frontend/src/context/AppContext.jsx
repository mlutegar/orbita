import React, { createContext, useContext, useReducer, useEffect } from 'react'

function defaultPipeline() {
  return { active: false, stage: null, suggestions: [], awaitingAdvance: false }
}

function initTheme() {
  try { return localStorage.getItem('theme') || 'dark' } catch { return 'dark' }
}

function initTabOrder() {
  try { return JSON.parse(localStorage.getItem('tabOrder') || '[]') } catch { return [] }
}

function initActiveKey() {
  try { return localStorage.getItem('activeKey') || null } catch { return null }
}

const initialState = {
  screen: 'picker',
  tabs: {},
  tabOrder: initTabOrder(),
  activeKey: initActiveKey(),
  openingNew: false,
  autoOn: false,
  autoLevel: 'tudo',   // perguntar | edicoes | tudo
  usageData: { session_usd: 0, total_usd: 0, by_project: {}, by_day: {}, tab_usd: {} },
  folders: [],
  quickPrompts: [],
  toastKey: null,
  showUsage: false,
  stagedFile: null,
  prefillInput: null,
  theme: initTheme(),
  portConflicts: [],   // [{key, ports, conflicts}] — avisos de conflito de porta
  sseDisconnected: false,
  tabDrafts: {},   // key -> bool: aba tem rascunho não enviado
  backend: 'claude',
  geminiModel: 'gemini-2.0-flash',
  pipelinePending: false,  // true quando usuário escolheu "Linha de Produção" antes de abrir projeto
}

function reducer(state, action) {
  switch (action.type) {
    case 'SET_SCREEN':
      return { ...state, screen: action.screen }

    case 'SET_FOLDERS':
      return { ...state, folders: action.folders }

    case 'SET_QUICK_PROMPTS':
      return { ...state, quickPrompts: action.quickPrompts }

    case 'SET_TABS':
      return { ...state, tabs: action.tabs }

    case 'SET_TAB_ORDER':
      return { ...state, tabOrder: action.tabOrder }

    case 'SET_ACTIVE_KEY':
      return { ...state, activeKey: action.key }

    case 'SET_OPENING_NEW':
      return { ...state, openingNew: action.value }

    case 'UPSERT_TAB': {
      const tabs = { ...state.tabs, [action.tab.key]: action.tab }
      const tabOrder = state.tabOrder.includes(action.tab.key)
        ? state.tabOrder
        : [...state.tabOrder, action.tab.key]
      return { ...state, tabs, tabOrder }
    }

    case 'REMOVE_TAB': {
      const tabs = { ...state.tabs }
      delete tabs[action.key]
      const tabOrder = state.tabOrder.filter(k => k !== action.key)
      return { ...state, tabs, tabOrder }
    }

    case 'SET_AUTO':
      return { ...state, autoOn: action.on, ...(action.level ? { autoLevel: action.level } : {}) }

    case 'SET_PLAN': {
      // Atualiza planOn dentro da aba específica
      const tab = state.tabs[action.key]
      if (!tab) return state
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, planOn: action.on } } }
    }

    case 'SET_USAGE':
      return { ...state, usageData: { ...state.usageData, ...action.data } }

    case 'SET_TOAST_KEY':
      return { ...state, toastKey: action.key }

    case 'SHOW_USAGE':
      return { ...state, showUsage: true }

    case 'HIDE_USAGE':
      return { ...state, showUsage: false }

    case 'SET_STAGED_FILE':
      return { ...state, stagedFile: action.file }

    case 'SET_PREFILL':
      return { ...state, prefillInput: action.text }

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

    case 'SET_THEME': {
      try { localStorage.setItem('theme', action.theme) } catch {}
      return { ...state, theme: action.theme }
    }

    case 'TAB_REORDER':
      return { ...state, tabOrder: action.tabOrder }

    case 'SWITCH_TAB': {
      const key = action.key
      const tb = state.tabs[key]
      if (!tb) return state
      const updatedTab = { ...tb, unread: false }
      const tabs = { ...state.tabs, [key]: updatedTab }
      const toastKey = state.toastKey === key ? null : state.toastKey
      return { ...state, tabs, activeKey: key, openingNew: false, toastKey, screen: 'chat' }
    }

    case 'HANDLE_HELLO': {
      const { m } = action
      const incoming = {}
      const newTabs = { ...state.tabs }
      const newTabOrder = [...state.tabOrder]

      ;(m.tabs || []).forEach(t => {
        if (!newTabs[t.key]) {
          newTabs[t.key] = { key: t.key, path: '', name: '', items: [], busy: false, weburl: null, ports: [], permId: null, permName: '', permSummary: '', unread: false, currentTool: null, sessionFiles: [], pipeline: defaultPipeline() }
          if (!newTabOrder.includes(t.key)) newTabOrder.push(t.key)
        }
        newTabs[t.key] = { ...newTabs[t.key], path: t.path, name: t.name, items: t.items || [], busy: !!t.busy, weburl: t.weburl || null, ports: t.ports || [], planOn: !!t.plan, pipeline: newTabs[t.key].pipeline || defaultPipeline() }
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

      const usageData = {
        ...state.usageData,
        session_usd: m.session_usd || 0,
        total_usd: m.total_usd || 0,
        by_project: m.by_project || {},
        by_day: m.by_day || {},
      }

      return {
        ...state,
        tabs: newTabs,
        tabOrder: newTabOrder,
        autoOn: !!m.auto,
        autoLevel: m.auto_level || state.autoLevel,
        backend: m.backend || state.backend,
        geminiModel: m.gemini_model || state.geminiModel,
        usageData,
      }
    }

    case 'SET_GEMINI_MODEL':
      return { ...state, geminiModel: action.model }

    case 'SET_PIPELINE_PENDING':
      return { ...state, pipelinePending: action.value }

    case 'PIPELINE_SET_STAGE': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const pipeline = { ...tab.pipeline, stage: action.stage, awaitingAdvance: false }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'PIPELINE_SET_AWAITING': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const pipeline = { ...tab.pipeline, awaitingAdvance: action.value }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'PIPELINE_SET_SUGGESTIONS': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const pipeline = { ...tab.pipeline, suggestions: action.suggestions }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'PIPELINE_TOGGLE_SUGGESTION': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      const suggestions = (tab.pipeline?.suggestions || []).map(s =>
        s.id === action.id ? { ...s, selected: !s.selected } : s
      )
      const pipeline = { ...tab.pipeline, suggestions }
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline } } }
    }

    case 'PIPELINE_EXIT': {
      const tab = state.tabs[action.key]
      if (!tab) return state
      return { ...state, tabs: { ...state.tabs, [action.key]: { ...tab, pipeline: defaultPipeline() } } }
    }

    case 'HANDLE_EVENT': {
      const { m } = action
      if (m.type === 'auto') return { ...state, autoOn: !!m.on, ...(m.level ? { autoLevel: m.level } : {}) }
      if (m.type === 'plan') {
        const tab = state.tabs[m.key]
        if (!tab) return state
        return { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, planOn: !!m.on } } }
      }
      if (m.type === 'usage') return { ...state, usageData: { ...state.usageData, ...m } }
      if (m.type === 'model_changed') return { ...state, geminiModel: m.model }
      if (m.type === 'rename') {
        const tab = state.tabs[m.key]
        if (!tab) return state
        return { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, name: m.name } } }
      }

      const key = m.key
      if (!key) return state

      const existingTab = state.tabs[key] || { key, path: '', name: '', items: [], busy: false, weburl: null, ports: [], permId: null, permName: '', permSummary: '', unread: false, currentTool: null, sessionFiles: [], pipeline: defaultPipeline() }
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
          if (state.pipelinePending) {
            pipeline = { active: true, stage: 'criando_plano', suggestions: [], awaitingAdvance: false }
            pipelinePending = false
          }
          const updated = { ...existingTab, path: m.path || existingTab.path, name: m.name || existingTab.name, items: m.items || [], busy: !!m.busy, weburl: m.weburl || null, ports: m.ports || existingTab.ports || [], planOn, sessionFiles: [], currentTool: null, projectQuickPrompts: m.project_quick_prompts || [], pipeline }
          newTabs[key] = updated
          let activeKey = state.activeKey
          let screen = state.screen
          let openingNew = state.openingNew
          if (state.openingNew || !state.activeKey || key === state.activeKey) {
            activeKey = key
            const updatedTab2 = { ...updated, unread: false }
            newTabs[key] = updatedTab2
            screen = 'chat'
            openingNew = false
          }
          return { ...newState, tabs: newTabs, activeKey, screen, openingNew, pipelinePending }
        }

        case 'closed': {
          // Limpa draft e fila do localStorage ao fechar a aba
          try { localStorage.removeItem(`draft_${key}`) } catch {}
          try { localStorage.removeItem(`queue_${key}`) } catch {}
          const tabs2 = { ...newTabs }
          delete tabs2[key]
          const tabOrder2 = newTabOrder.filter(k => k !== key)
          let activeKey = state.activeKey
          let screen = state.screen
          if (toastKey === key) toastKey = null
          if (state.activeKey === key) {
            activeKey = null
            if (tabOrder2.length) {
              activeKey = tabOrder2[0]
              const tb0 = tabs2[activeKey]
              if (tb0) tabs2[activeKey] = { ...tb0, unread: false }
              screen = 'chat'
            } else {
              screen = 'picker'
            }
          }
          return { ...newState, tabs: tabs2, tabOrder: tabOrder2, activeKey, screen, toastKey }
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
          if (!m.busy && m.cost) {
            const it = { type: 'sys', text: '(custo: $' + Number(m.cost || 0).toFixed(4) + ')' }
            items = [...items, it]
          }
          let pipeline = existingTab.pipeline || defaultPipeline()
          // Quando Claude termina e pipeline está ativo, sinalizar que pode avançar
          if (!m.busy && pipeline.active && pipeline.stage !== 'finalizado' && !pipeline.awaitingAdvance) {
            pipeline = { ...pipeline, awaitingAdvance: true }
          }
          const updated = { ...existingTab, busy: !!m.busy, items, currentTool: m.busy ? existingTab.currentTool : null, pipeline }
          newTabs[key] = updated
          return { ...newState, tabs: newTabs }
        }

        case 'weburl': {
          const updated = { ...existingTab, weburl: m.url }
          newTabs[key] = updated
          return { ...newState, tabs: newTabs }
        }

        default: {
          const items = [...existingTab.items, m]
          let unread = existingTab.unread
          if (key !== state.activeKey && m.type !== 'sys') unread = true
          // Rastreia ferramenta atual e arquivos criados na sessão
          let currentTool = existingTab.currentTool
          let sessionFiles = existingTab.sessionFiles || []
          if (m.type === 'tool') {
            currentTool = m.name
            if (m.file_path) {
              const fileName = m.file_path.replace(/\\/g, '/').split('/').pop()
              const exists = sessionFiles.some(f => f.path === m.file_path)
              if (!exists) sessionFiles = [...sessionFiles, { name: fileName, path: m.file_path, tool: m.name }]
            }
          }
          const updated = { ...existingTab, items, unread, currentTool, sessionFiles }
          newTabs[key] = updated
          return { ...newState, tabs: newTabs }
        }
      }
    }

    default:
      return state
  }
}

export const AppContext = createContext(null)

export function AppProvider({ children }) {
  const [state, dispatch] = useReducer(reducer, initialState)

  // Persiste activeKey e tabOrder no localStorage
  useEffect(() => {
    try { localStorage.setItem('activeKey', state.activeKey || '') } catch {}
  }, [state.activeKey])

  useEffect(() => {
    try { localStorage.setItem('tabOrder', JSON.stringify(state.tabOrder)) } catch {}
  }, [state.tabOrder])

  return (
    <AppContext.Provider value={{ state, dispatch }}>
      {children}
    </AppContext.Provider>
  )
}

export function useApp() {
  return useContext(AppContext)
}
