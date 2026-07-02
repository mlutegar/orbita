import React, { useEffect } from 'react'
import { AppProvider, useApp } from './context/AppContext'
import useSSE from './hooks/useSSE'
import TabBar from './components/TabBar'
import Toast from './components/Toast'
import UsagePanel from './components/UsagePanel'
import HomeScreen from './components/screens/HomeScreen'
import PickerScreen from './components/screens/PickerScreen'
import SettingsScreen from './components/screens/SettingsScreen'
import ChatScreen from './components/screens/ChatScreen'
import PortsScreen from './components/screens/PortsScreen'
import PromptHistoryScreen from './components/screens/PromptHistoryScreen'
import OverviewScreen from './components/screens/OverviewScreen'
import SessionHistoryScreen from './components/screens/SessionHistoryScreen'

function SSEListener() {
  useSSE()
  return null
}

function AppInner() {
  const { state, dispatch } = useApp()

  useEffect(() => {
    document.body.classList.toggle('light', state.theme === 'light')
  }, [state.theme])

  // Primeira abertura sem abas → mostrar HomeScreen
  useEffect(() => {
    if (state.tabOrder.length === 0) {
      dispatch({ type: 'SET_SCREEN', screen: 'home' })
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // Título dinâmico da aba do browser
  useEffect(() => {
    const { activeKey, tabs } = state
    const tab = activeKey ? tabs[activeKey] : null
    if (tab?.name) {
      const prefix = tab.busy ? '⏳ ' : tab.permId ? '⚠️ ' : ''
      document.title = prefix + tab.name + ' — Claude'
    } else {
      document.title = 'Claude'
    }
  }, [state.activeKey, state.tabs])

  return (
    <>
      <SSEListener />
      <TabBar />
      <Toast />
      <div id="screens">
        <HomeScreen active={state.screen === 'home'} />
        <PickerScreen active={state.screen === 'picker'} />
        <SettingsScreen active={state.screen === 'settings'} />
        <PortsScreen active={state.screen === 'ports'} />
        <PromptHistoryScreen active={state.screen === 'prompt_history'} />
        <ChatScreen active={state.screen === 'chat'} />
        <OverviewScreen active={state.screen === 'overview'} />
        <SessionHistoryScreen active={state.screen === 'session_history'} />
      </div>
      <UsagePanel />
    </>
  )
}

export default function App() {
  return (
    <AppProvider>
      <AppInner />
    </AppProvider>
  )
}
