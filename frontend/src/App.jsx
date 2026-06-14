import React from 'react'
import { AppProvider, useApp } from './context/AppContext'
import useSSE from './hooks/useSSE'
import TabBar from './components/TabBar'
import Toast from './components/Toast'
import UsagePanel from './components/UsagePanel'
import PickerScreen from './components/screens/PickerScreen'
import SettingsScreen from './components/screens/SettingsScreen'
import ChatScreen from './components/screens/ChatScreen'

function SSEListener() {
  useSSE()
  return null
}

function AppInner() {
  const { state } = useApp()

  return (
    <>
      <SSEListener />
      <TabBar />
      <Toast />
      <div id="screens">
        <PickerScreen active={state.screen === 'picker'} />
        <SettingsScreen active={state.screen === 'settings'} />
        <ChatScreen active={state.screen === 'chat'} />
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
