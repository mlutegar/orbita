import React, { useRef } from 'react'
import { useApp } from '../context/AppContext'
import useNav from '../hooks/useNav'
import { withShortcut } from '../hooks/shortcuts'

/**
 * Sidebar vertical (desktop) — substitui a bottom-nav em telas ≥900px.
 * Colapsa (só ícones) / expande (ícones + rótulos + lista de abas).
 * Estado (colapso e largura) persistido via AppContext.
 */
export default function Sidebar() {
  const { state, dispatch } = useApp()
  const { theme, tabs, tabOrder, activeKey, usageData, sseDisconnected, sidebarCollapsed, sidebarWidth } = state
  const { screen, pending, badge, goChat, goOverview, newTab, openMenu } = useNav()
  const activePipelineCount = Object.values(tabs || {}).filter(t => t?.pipeline?.active).length
  const dragging = useRef(false)

  const collapsed = sidebarCollapsed
  const toggle = () => dispatch({ type: 'SET_SIDEBAR' })
  const toggleTheme = () =>
    dispatch({ type: 'SET_THEME', theme: theme === 'light' ? 'dark' : 'light' })
  const badgeClass = pending ? 'sb-badge sb-badge--warn' : 'sb-badge sb-badge--done'

  const activeTab = activeKey ? tabs[activeKey] : null

  // ── Resize por arraste da borda direita ──────────────────────────────────
  function onDragStart(e) {
    e.preventDefault()
    dragging.current = true
    const move = ev => {
      if (!dragging.current) return
      dispatch({ type: 'SET_SIDEBAR_WIDTH', width: ev.clientX })
    }
    const up = () => {
      dragging.current = false
      window.removeEventListener('mousemove', move)
      window.removeEventListener('mouseup', up)
    }
    window.addEventListener('mousemove', move)
    window.addEventListener('mouseup', up)
  }

  function switchTo(key) {
    dispatch({ type: 'SWITCH_TAB', key })
  }

  function tabPrefix(tb, isActive) {
    if (tb.busy) return '⏳'
    if (tb.unread && !isActive) return '🟢'
    if (tb.permId && !isActive) return '⚠'
    return ''
  }

  return (
    <aside
      className={'sidebar' + (collapsed ? ' collapsed' : '')}
      style={collapsed ? undefined : { width: sidebarWidth + 'px' }}
    >
      {/* Cabeçalho: logo + conexão + toggle */}
      <div className="sb-header">
        <span className="sb-logo" title="Claude Web">◆</span>
        {!collapsed && <span className="sb-brand">Claude</span>}
        {!collapsed && (
          <span
            className={'sb-conn ' + (sseDisconnected ? 'off' : 'on')}
            title={sseDisconnected ? 'Desconectado' : 'Conectado'}
          />
        )}
        <button className="sb-toggle" onClick={toggle} title={withShortcut(collapsed ? 'Expandir' : 'Recolher', 'toggleSidebar')}>
          {collapsed ? '»' : '«'}
        </button>
      </div>

      {/* Aba ativa em destaque */}
      {!collapsed && activeTab && (
        <div className="sb-active" title={activeTab.path || activeTab.name}>
          <span className="sb-active-dot" />
          <span className="sb-active-name">{activeTab.name}</span>
        </div>
      )}

      <div className="sb-items">
        <button
          className={'sb-btn' + (screen === 'chat' ? ' active' : '')}
          onClick={goChat}
          disabled={!activeKey}
          data-tip="Chat"
          title="Conversa ativa"
        >
          <span className="sb-icon">💬</span>
          <span className="sb-label">Chat</span>
        </button>

        <button
          className={'sb-btn' + (screen === 'overview' ? ' active' : '')}
          onClick={goOverview}
          data-tip="Abas"
          title="Todas as abas"
        >
          <span className="sb-icon">⊞</span>
          <span className="sb-label">Abas</span>
          {badge > 0 && <span className={badgeClass}>{badge}</span>}
        </button>

        <button className="sb-btn" onClick={newTab} data-tip="Nova aba" title={withShortcut('Nova aba', 'newTab')}>
          <span className="sb-icon">＋</span>
          <span className="sb-label">Nova</span>
        </button>

        <button
          className={'sb-btn' + (screen === 'terminal' ? ' active' : '')}
          onClick={() => dispatch({ type: 'SET_SCREEN', screen: 'terminal' })}
          disabled={!activeKey}
          data-tip="Terminal"
          title="Terminal do projeto"
        >
          <span className="sb-icon">🖥{activeTab?.termRunning ? '●' : ''}</span>
          <span className="sb-label">Terminal</span>
        </button>

        <button
          className={'sb-btn' + (screen === 'pipeline_manager' ? ' active' : '')}
          onClick={() => dispatch({ type: 'SET_SCREEN', screen: 'pipeline_manager' })}
          data-tip="Produção"
          title="Gerenciador da Linha de Produção"
          style={{ position: 'relative' }}
        >
          <span className="sb-icon">🏭</span>
          <span className="sb-label">Produção</span>
          {activePipelineCount > 0 && (
            <span className="sb-badge sb-badge--warn" style={{ fontSize: '10px', minWidth: '16px', height: '16px', lineHeight: '16px' }}>
              {activePipelineCount}
            </span>
          )}
        </button>
      </div>

      {/* Lista de abas abertas (só expandida) */}
      {!collapsed && tabOrder.length > 0 && (
        <div className="sb-tablist">
          <div className="sb-tablist-title">Abas abertas</div>
          {tabOrder.map(key => {
            const tb = tabs[key]
            if (!tb) return null
            const isActive = key === activeKey
            const cost = (usageData.tab_usd || {})[key]
            const pre = tabPrefix(tb, isActive)
            return (
              <button
                key={key}
                className={'sb-tab' + (isActive ? ' active' : '')}
                onClick={() => switchTo(key)}
                title={tb.path || tb.name}
              >
                {pre && <span className="sb-tab-pre">{pre}</span>}
                <span className="sb-tab-name">{tb.name}</span>
                {cost > 0 && <span className="sb-tab-cost">${Number(cost).toFixed(2)}</span>}
              </button>
            )
          })}
        </div>
      )}

      <div className="sb-spacer" />

      <button className="sb-btn" onClick={openMenu} data-tip="Menu" title="Menu">
        <span className="sb-icon">☰</span>
        <span className="sb-label">Menu</span>
      </button>
      <button className="sb-btn" onClick={toggleTheme} data-tip="Tema" title="Alternar tema">
        <span className="sb-icon">{theme === 'light' ? '🌙' : '☀️'}</span>
        <span className="sb-label">{theme === 'light' ? 'Tema escuro' : 'Tema claro'}</span>
      </button>

      {/* Handle de resize (só expandida) */}
      {!collapsed && <div className="sb-resize" onMouseDown={onDragStart} title="Arraste para redimensionar" />}
    </aside>
  )
}
