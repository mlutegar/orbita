import React, { createContext, useContext, useReducer } from 'react'

function initTheme() {
  try { return localStorage.getItem('theme') || 'dark' } catch { return 'dark' }
}

const initialState = {
  screen: 'picker',
  tabs: {},
  tabOrder: [],
  activeKey: null,
  openingNew: false,
  autoOn: false,
  usageData: { session_usd: 0, total_usd: 0, by_project: {}, by_day: {}, tab_usd: {} },
  folders: [],
  quickPrompts: [],
  toastKey: null,
  showUsage: false,
  stagedFile: null,
  prefillInput: null,
  theme: initTheme(),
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
      return { ...state, autoOn: action.on }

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
          newTabs[t.key] = { key: t.key, path: '', name: '', items: [], busy: false, weburl: null, permId: null, permName: '', permSummary: '', unread: false }
          if (!newTabOrder.includes(t.key)) newTabOrder.push(t.key)
        }
        newTabs[t.key] = { ...newTabs[t.key], path: t.path, name: t.name, items: t.items || [], busy: !!t.busy, weburl: t.weburl || null }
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
        usageData,
      }
    }

    case 'HANDLE_EVENT': {
      const { m } = action
      if (m.type === 'auto') return { ...state, autoOn: !!m.on }
      if (m.type === 'usage') return { ...state, usageData: { ...state.usageData, ...m } }
      if (m.type === 'rename') {
        const tab = state.tabs[m.key]
        if (!tab) return state
        return { ...state, tabs: { ...state.tabs, [m.key]: { ...tab, name: m.name } } }
      }

      const key = m.key
      if (!key) return state

      const existingTab = state.tabs[key] || { key, path: '', name: '', items: [], busy: false, weburl: null, permId: null, permName: '', permSummary: '', unread: false }
      let newTabs = { ...state.tabs }
      let newTabOrder = [...state.tabOrder]
      if (!newTabs[key]) newTabOrder = [...newTabOrder, key]

      let newState = { ...state, tabs: newTabs, tabOrder: newTabOrder }
      let toastKey = state.toastKey

      switch (m.type) {
        case 'load': {
          const updated = { ...existingTab, path: m.path || existingTab.path, name: m.name || existingTab.name, items: m.items || [], busy: !!m.busy, weburl: m.weburl || null }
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
          return { ...newState, tabs: newTabs, activeKey, screen, openingNew }
        }

        case 'closed': {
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
            const it = { type: 'sys', text: '(custo: $' + Number(m.cost).toFixed(4) + ')' }
            items = [...items, it]
          }
          const updated = { ...existingTab, busy: !!m.busy, items }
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
          const updated = { ...existingTab, items, unread }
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
  return (
    <AppContext.Provider value={{ state, dispatch }}>
      {children}
    </AppContext.Provider>
  )
}

export function useApp() {
  return useContext(AppContext)
}
