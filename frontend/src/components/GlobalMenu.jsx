import React from 'react'
import { useApp } from '../context/AppContext'
import useSwipeClose from '../hooks/useSwipeClose'
import useInstallPrompt from '../hooks/useInstallPrompt'

/**
 * Menu global (☰) para as telas fora do chat.
 * Na tela de chat, quem renderiza o menu (rico, com ações da aba) é a própria
 * ChatScreen — por isso aqui só mostramos quando screen !== 'chat'.
 */
export default function GlobalMenu() {
  const { state, dispatch } = useApp()
  const { menuOpen, screen, theme } = state
  const { canInstall, promptInstall } = useInstallPrompt()

  const close = () => dispatch({ type: 'SET_MENU', open: false })
  const swipe = useSwipeClose(close)

  if (!menuOpen || screen === 'chat') return null

  const go = screen => { close(); dispatch({ type: 'SET_SCREEN', screen }) }
  const openUsage = () => { close(); window.__openUsage?.() }
  const toggleTheme = () => dispatch({ type: 'SET_THEME', theme: theme === 'light' ? 'dark' : 'light' })
  const install = () => { close(); promptInstall() }

  return (
    <div className="menu-overlay" onClick={close}>
      <div className="menu-sheet" onClick={e => e.stopPropagation()} {...swipe}>
        <div className="menu-handle" />

        <div className="menu-section-title">Ir para</div>
        <button className="menu-item" onClick={() => go('picker')}>📂 Projetos</button>
        <button className="menu-item" onClick={() => go('overview')}>⊞ Todas as abas</button>
        <button className="menu-item" onClick={() => go('session_history')}>📚 Sessões anteriores</button>
        <button className="menu-item" onClick={() => go('prompt_history')}>📜 Histórico de prompts</button>

        <div className="menu-section-title">Sistema</div>
        <button className="menu-item" onClick={openUsage}>💰 Ver uso / custo</button>
        <button className="menu-item" onClick={() => go('ports')}>🔌 Portas</button>
        <button className="menu-item" onClick={() => go('settings')}>⚙️ Configurações</button>
        <button className="menu-item" onClick={toggleTheme}>
          {theme === 'light' ? '🌙 Tema escuro' : '☀️ Tema claro'}
        </button>
        {canInstall && (
          <button className="menu-item" onClick={install}>📲 Instalar app</button>
        )}
      </div>
    </div>
  )
}
