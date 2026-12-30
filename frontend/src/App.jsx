import React, { useEffect, lazy, Suspense } from 'react'
import { AppProvider, useApp } from './context/AppContext'
import { UiActionsProvider } from './context/UiActionsContext'
import { AuthProvider } from './context/AuthContext'
import useSSE from './hooks/useSSE'
import useAuth from './hooks/useAuth'
import TabBar from './components/TabBar'
import Toast from './components/Toast'
import Flash from './components/Flash'
import UsagePanel from './components/UsagePanel'
import PickerScreen from './components/screens/PickerScreen'
import TabNameHost from './components/TabNameHost'
import BgTasksHost from './components/BgTasksHost'
import SettingsScreen from './components/screens/SettingsScreen'
import ChatScreen from './components/screens/ChatScreen'
import HomeScreen from './components/screens/HomeScreen'
import TerminalScreen from './components/screens/TerminalScreen'
import FilesScreen from './components/screens/FilesScreen'
import LoginScreen from './components/screens/LoginScreen'
import AuthOffline from './components/auth/AuthOffline'
import GlobalMenu from './components/GlobalMenu'
import ConfirmDialog from './components/ConfirmDialog'
import MobileLinkModal from './components/MobileLinkModal'
import UpdateBanner from './components/UpdateBanner'
import OpenFailedModal from './components/OpenFailedModal'
import WindowsPanel from './components/WindowsPanel'
import useNativeWindows, { useReportWindow } from './hooks/useNativeWindows'
import Sidebar from './components/Sidebar'
import { syncStatusBar } from './utils/statusBar'
import useViewportHeight from './hooks/useViewportHeight'
import useKeyboardShortcuts from './hooks/useKeyboardShortcuts'
import useAppLifecycle from './hooks/useAppLifecycle'
import useTabBarHidden from './hooks/useTabBarHidden'
import useBrowserBack from './hooks/useBrowserBack'
import { useUiActions } from './context/UiActionsContext'
import Icon from './components/Icon'
import ModeSwitch from './components/ModeSwitch'
import useIsMobile from './hooks/useIsMobile'
import './components/home.css'

// Telas menos usadas carregadas sob demanda (reduz bundle inicial)
const PortsScreen            = lazy(() => import('./components/screens/PortsScreen'))
const ProjectPortsManagerScreen = lazy(() => import('./components/screens/ProjectPortsManagerScreen'))
const PromptHistoryScreen    = lazy(() => import('./components/screens/PromptHistoryScreen'))
const OverviewScreen         = lazy(() => import('./components/screens/OverviewScreen'))
const SessionHistoryScreen   = lazy(() => import('./components/screens/SessionHistoryScreen'))
const TabHistoryScreen       = lazy(() => import('./components/screens/TabHistoryScreen'))
const FileDownloadScreen     = lazy(() => import('./components/screens/FileDownloadScreen'))
const ImageGenScreen         = lazy(() => import('./components/screens/ImageGenScreen'))
const ObrainScreen           = lazy(() => import('./components/screens/ObrainScreen'))
const ArquivosScreen         = lazy(() => import('./components/arquivos/ArquivosScreen'))

function SSEListener() {
  useSSE()
  return null
}

// P10.1.25: no celular o alternador Início | Abas | Brain fica numa faixa fina no topo de todas as telas; some enquanto o teclado está aberto.
function MobileModeBar() {
  useEffect(() => {
    const field = (el) => !!el && (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT' || el.isContentEditable)
    const on = (e) => { if (field(e.target)) document.body.classList.add('kbd-open') }
    const off = () => setTimeout(() => { if (!field(document.activeElement)) document.body.classList.remove('kbd-open') }, 120)
    document.addEventListener('focusin', on); document.addEventListener('focusout', off)
    return () => { document.removeEventListener('focusin', on); document.removeEventListener('focusout', off); document.body.classList.remove('kbd-open') }
  }, [])
  return <ModeSwitch className="mode-switch--bar" />
}

function AppInner() {
  const { state, dispatch } = useApp()
  const isMobileUi = useIsMobile()
  const { invoke } = useUiActions()

  useViewportHeight()
  useReportWindow(useNativeWindows().available)   // P1.4: janela informa a conversa selecionada
  useKeyboardShortcuts()
  useAppLifecycle()
  useBrowserBack()
  const tabBarHidden = useTabBarHidden()

  useEffect(() => {
    document.body.classList.toggle('light', state.theme === 'light')
    syncStatusBar(state.theme)
  }, [state.theme])

  // P44: Quick Prompts (cards) valem em qualquer tela, não só depois de abrir Projetos/Configurações.
  useEffect(() => {
    import('./api').then(({ apiFetch }) => {
      apiFetch('/api/quick_prompts').then(r => r.json()).then(d => {
        if (Array.isArray(d?.cards)) dispatch({ type: 'SET_QUICK_PROMPTS', quickPrompts: d.cards })
      }).catch(() => {})
    })
  }, [])  // eslint-disable-line react-hooks/exhaustive-deps

  // Relatório da migração de histórico legado → store durável (uma vez). (#2)
  useEffect(() => {
    let done = false
    import('./api').then(({ apiFetch }) => {
      if (done) return
      apiFetch('/api/history/migration').then(r => r.json()).then(d => {
        const rep = d && d.report
        if (rep && (rep.tabs || rep.items)) {
          const failed = (rep.failed || []).length
          dispatch({ type: 'SET_FLASH', flash: {
            text: `Histórico migrado: ${rep.tabs} aba(s), ${rep.items} mensagem(ns)`
              + (failed ? ` · ${failed} não recuperável(is)` : ''),
            kind: 'ok', duration: 6000,
          } })
        }
      }).catch(() => {})
    })
    return () => { done = true }
  }, [])  // eslint-disable-line react-hooks/exhaustive-deps

  // Dica única: quando a barra de abas está oculta, avisa onde as abas foram parar.
  useEffect(() => {
    if (tabBarHidden && !state.tabBarHintSeen) {
      dispatch({ type: 'SET_FLASH', flash: { text: 'As abas agora ficam na barra lateral (toque no menu)', kind: 'ok' } })
      dispatch({ type: 'TABBAR_HINT_SEEN' })
    }
  }, [tabBarHidden, state.tabBarHintSeen])

  // Bandeja > "Parear celular" abre a janela com #pair: mostra o QR de pareamento.
  useEffect(() => {
    const openPair = () => {
      if (location.hash !== '#pair') return
      history.replaceState(null, '', location.pathname + location.search)
      invoke('openMobileLink')
    }
    openPair()
    window.addEventListener('hashchange', openPair)
    return () => window.removeEventListener('hashchange', openPair)
  }, [invoke])

  // Bandeja > nova versao: a janela abre com #updates -> Configuracoes, ja na secao Atualizacoes.
  useEffect(() => {
    const openUpdates = () => {
      if (location.hash !== '#updates') return
      history.replaceState(null, '', location.pathname + location.search)
      dispatch({ type: 'SET_SCREEN', screen: 'settings' })
      window.dispatchEvent(new CustomEvent('orbita-settings-section', { detail: 'atualizacoes' }))
    }
    openUpdates()
    window.addEventListener('hashchange', openUpdates)
    return () => window.removeEventListener('hashchange', openUpdates)
  }, [dispatch])

  // Aplica tamanho de fonte salvo nas Settings ao carregar
  useEffect(() => {
    try {
      const saved = Number(localStorage.getItem('chatFontSize'))
      if (saved >= 12 && saved <= 22) {
        document.documentElement.style.setProperty('--msg-font-size', saved + 'px')
      }
    } catch {}
  }, [])

  // Deep-link externo (ex.: botão "Abrir no Claude" do TaskFlow): a URL traz
  // ?key=<tabKey>. Quando a aba correspondente já estiver carregada (via HELLO),
  // focamos nela e limpamos o parâmetro da URL para não reativar em recargas.
  useEffect(() => {
    let key
    try { key = new URLSearchParams(location.search).get('key') } catch { key = null }
    if (!key) return
    if (state.tabs[key]) {
      dispatch({ type: 'SWITCH_TAB', key })
      try {
        const url = new URL(location.href)
        url.searchParams.delete('key')
        window.history.replaceState({}, '', url.toString())
      } catch {}
    }
  }, [state.tabs, dispatch])

  // P45: link do Telegram (/arquivo) -> ?orbita_file=<caminho absoluto>: abre o arquivo na aba Arquivos do projeto.
  useEffect(() => {
    let p
    try { p = new URLSearchParams(location.search).get('orbita_file') } catch { p = null }
    if (!p) return
    try {
      const url = new URL(location.href)
      url.searchParams.delete('orbita_file')
      window.history.replaceState({}, '', url.toString())
    } catch {}
    import('./components/files/filesApi').then(async ({ pfGet }) => {
      const r = await pfGet('locate', '', { path: p })
      if (r.ok) dispatch({ type: 'FILES_OPEN', project: r.data.project, name: r.data.project.replace(/[\\/]+$/, '').split(/[\\/]/).pop(), rel: r.data.rel })
      else dispatch({ type: 'SET_FLASH', flash: { text: 'Arquivo fora das pastas permitidas', kind: 'err' } })
    })
  }, [dispatch])

  // P46: link do Telegram (abrir_arquivos) -> ?orbita_files=<pasta do projeto>: abre a aba Arquivos desse projeto.
  // A pasta continua sujeita às mesmas permissões do servidor (a API de arquivos recusa o que estiver fora).
  useEffect(() => {
    let p
    try { p = new URLSearchParams(location.search).get('orbita_files') } catch { p = null }
    if (!p) return
    try {
      const url = new URL(location.href)
      url.searchParams.delete('orbita_files')
      window.history.replaceState({}, '', url.toString())
    } catch {}
    dispatch({ type: 'FILES_OPEN', project: p, name: p.replace(/[\\/]+$/, '').split(/[\\/]/).pop() })
  }, [dispatch])

  // Título dinâmico da aba do browser (inclui custo da sessão)
  useEffect(() => {
    const { activeKey, tabs, usageData } = state
    const tab = activeKey ? tabs[activeKey] : null
    const sessionUsd = usageData?.session_usd || 0
    const costStr = sessionUsd > 0 ? ` · $${sessionUsd.toFixed(3)}` : ''
    if (tab?.name) {
      const prefix = tab.busy ? '… ' : tab.permId ? '(!) ' : ''
      document.title = prefix + tab.name + costStr + ' — Órbita'
    } else {
      document.title = 'Órbita' + costStr
    }
  }, [state.activeKey, state.tabs, state.usageData])

  return (
    <>
      <SSEListener />
      {!state.focusMode && <Sidebar />}
      <div className="main-col">
      {!state.focusMode && isMobileUi && <MobileModeBar />}
      {!state.focusMode && !tabBarHidden && <TabBar />}
      <Toast />
      {state.sseDisconnected && (
        <div style={{
          position: 'fixed', top: 'var(--sat, 0px)', left: 0, right: 0, zIndex: 9999,
          background: 'var(--red-dim)', color: 'var(--t-red2)',
          borderBottom: '1px solid #ef4444',
          padding: '8px 16px',
          display: 'flex', alignItems: 'center', gap: '10px',
          fontSize: '13px', fontWeight: 600,
          animation: 'pulse 1.5s ease-in-out infinite',
        }}>
          <span style={{ flex: 1 }}><Icon name="warn" /> Desconectado do servidor — reconectando…</span>
          <button
            onClick={() => location.reload()}
            style={{
              fontSize: '12px', padding: '4px 12px', borderRadius: '8px',
              background: '#991b1b', border: '1px solid #ef4444',
              color: 'var(--t-red2)', cursor: 'pointer', fontWeight: 700,
            }}
          ><Icon name="refresh" /> Recarregar</button>
        </div>
      )}
      <div className="screens-split">
      <div id="screens" style={state.sseDisconnected ? { paddingTop: '37px' } : {}}>
        <HomeScreen active={state.screen === 'home'} />
        <PickerScreen active={state.screen === 'picker'} />
        <SettingsScreen active={state.screen === 'settings'} />
        <ChatScreen active={state.screen === 'chat'} />
        <TerminalScreen active={state.screen === 'terminal'} />
        <FilesScreen active={state.screen === 'files'} />
        <Suspense fallback={null}>
          <PortsScreen active={state.screen === 'ports'} />
          <ProjectPortsManagerScreen active={state.screen === 'project_ports'} />
          <PromptHistoryScreen active={state.screen === 'prompt_history'} />
          <OverviewScreen active={state.screen === 'overview'} />
          <SessionHistoryScreen active={state.screen === 'session_history'} />
          <TabHistoryScreen active={state.screen === 'tab_history'} />
          <FileDownloadScreen active={state.screen === 'file_download'} />
          <ImageGenScreen        active={state.screen === 'image_gen'} />
          <ObrainScreen          active={state.screen === 'obrain'} />
        </Suspense>
        <Suspense fallback={null}>
          <ArquivosScreen        active={state.screen === 'arquivos'} />
        </Suspense>
      </div>
      </div>
      </div>
      <GlobalMenu />
      <ConfirmDialog />
      <MobileLinkModal />
      <UpdateBanner />
      <TabNameHost />
      <BgTasksHost />
      <OpenFailedModal />
      <WindowsPanel />
      <UsagePanel />
      <Flash />
    </>
  )
}

function AuthGate() {
  const { user, loading, dbEnabled, offline, expired, login, logout, refetch } = useAuth()

  // Enquanto verifica autenticação, mostra loading mínimo
  if (loading) {
    return (
      <div style={{
        minHeight: '100dvh', display: 'flex',
        alignItems: 'center', justifyContent: 'center',
        background: 'var(--bg, var(--z900))',
        color: 'var(--muted, #888)', fontSize: '14px',
      }}>
        Carregando…
      </div>
    )
  }

  // Servidor não respondeu na abertura
  if (offline && !user) return <AuthOffline onRetry={refetch} />

  // DB ativo + não autenticado → tela de login
  if (dbEnabled && !user) {
    return <LoginScreen onAuth={login} reason={expired ? 'expired' : undefined} />
  }

  // Autenticado (ou modo legado sem DB)
  return (
    <AuthProvider value={{ user, dbEnabled, logout }}>
      <AppProvider>
        <UiActionsProvider>
          <AppInner />
        </UiActionsProvider>
      </AppProvider>
    </AuthProvider>
  )
}

export default function App() {
  return <AuthGate />
}
