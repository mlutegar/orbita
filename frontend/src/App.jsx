import React, { useEffect } from 'react'
import { AppProvider, useApp } from './context/AppContext'
import { UiActionsProvider } from './context/UiActionsContext'
import useSSE from './hooks/useSSE'
import TabBar from './components/TabBar'
import Toast from './components/Toast'
import Flash from './components/Flash'
import UsagePanel from './components/UsagePanel'
import HomeScreen from './components/screens/HomeScreen'
import PickerScreen from './components/screens/PickerScreen'
import SettingsScreen from './components/screens/SettingsScreen'
import ChatScreen from './components/screens/ChatScreen'
import PortsScreen from './components/screens/PortsScreen'
import ProjectPortsManagerScreen from './components/screens/ProjectPortsManagerScreen'
import PromptHistoryScreen from './components/screens/PromptHistoryScreen'
import OverviewScreen from './components/screens/OverviewScreen'
import SessionHistoryScreen from './components/screens/SessionHistoryScreen'
import TerminalScreen from './components/screens/TerminalScreen'
import FileDownloadScreen from './components/screens/FileDownloadScreen'
import PipelineManagerScreen from './components/screens/PipelineManagerScreen'
import BottomNav from './components/chat/BottomNav'
import GlobalMenu from './components/GlobalMenu'
import Sidebar from './components/Sidebar'
import useViewportHeight from './hooks/useViewportHeight'
import useKeyboardShortcuts from './hooks/useKeyboardShortcuts'

function SSEListener() {
  useSSE()
  return null
}

function AppInner() {
  const { state, dispatch } = useApp()

  useViewportHeight()
  useKeyboardShortcuts()

  useEffect(() => {
    document.body.classList.toggle('light', state.theme === 'light')
  }, [state.theme])

  // Aplica tamanho de fonte salvo nas Settings ao carregar
  useEffect(() => {
    try {
      const saved = Number(localStorage.getItem('chatFontSize'))
      if (saved >= 12 && saved <= 22) {
        document.documentElement.style.setProperty('--msg-font-size', saved + 'px')
      }
    } catch {}
  }, [])

  // Primeira abertura sem abas → mostrar HomeScreen
  useEffect(() => {
    if (state.tabOrder.length === 0) {
      dispatch({ type: 'SET_SCREEN', screen: 'home' })
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // Título dinâmico da aba do browser (inclui custo da sessão)
  useEffect(() => {
    const { activeKey, tabs, usageData } = state
    const tab = activeKey ? tabs[activeKey] : null
    const sessionUsd = usageData?.session_usd || 0
    const costStr = sessionUsd > 0 ? ` · $${sessionUsd.toFixed(3)}` : ''
    if (tab?.name) {
      const prefix = tab.busy ? '⏳ ' : tab.permId ? '⚠️ ' : ''
      document.title = prefix + tab.name + costStr + ' — Claude'
    } else {
      document.title = 'Claude' + costStr
    }
  }, [state.activeKey, state.tabs, state.usageData])

  return (
    <>
      <SSEListener />
      <Sidebar />
      <div className="main-col">
      <TabBar />
      <Toast />
      {state.sseDisconnected && (
        <div style={{
          position: 'fixed', top: 0, left: 0, right: 0, zIndex: 9999,
          background: '#7f1d1d', color: '#fca5a5',
          borderBottom: '1px solid #ef4444',
          padding: '8px 16px',
          display: 'flex', alignItems: 'center', gap: '10px',
          fontSize: '13px', fontWeight: 600,
          animation: 'pulse 1.5s ease-in-out infinite',
        }}>
          <span style={{ flex: 1 }}>⚠️ Desconectado do servidor — reconectando…</span>
          <button
            onClick={() => location.reload()}
            style={{
              fontSize: '12px', padding: '4px 12px', borderRadius: '8px',
              background: '#991b1b', border: '1px solid #ef4444',
              color: '#fca5a5', cursor: 'pointer', fontWeight: 700,
            }}
          >↺ Recarregar</button>
        </div>
      )}
      <div id="screens" style={state.sseDisconnected ? { paddingTop: '37px' } : {}}>
        <HomeScreen active={state.screen === 'home'} />
        <PickerScreen active={state.screen === 'picker'} />
        <SettingsScreen active={state.screen === 'settings'} />
        <PortsScreen active={state.screen === 'ports'} />
        <ProjectPortsManagerScreen active={state.screen === 'project_ports'} />
        <PromptHistoryScreen active={state.screen === 'prompt_history'} />
        <ChatScreen active={state.screen === 'chat'} />
        <OverviewScreen active={state.screen === 'overview'} />
        <SessionHistoryScreen active={state.screen === 'session_history'} />
        <TerminalScreen active={state.screen === 'terminal'} />
        <FileDownloadScreen active={state.screen === 'file_download'} />
        <PipelineManagerScreen active={state.screen === 'pipeline_manager'} />
      </div>
      <BottomNav />
      </div>
      <GlobalMenu />
      <UsagePanel />
      <Flash />
    </>
  )
}

export default function App() {
  return (
    <AppProvider>
      <UiActionsProvider>
        <AppInner />
      </UiActionsProvider>
    </AppProvider>
  )
}
