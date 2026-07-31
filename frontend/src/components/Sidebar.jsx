import React, { useRef, useEffect } from 'react'
import { useApp } from '../context/AppContext'
import useNav from '../hooks/useNav'
import { withShortcut } from '../hooks/shortcuts'
import { MessageSquare, LayoutGrid, Plus, Terminal, Factory, Settings, Sun, Moon, Menu } from 'lucide-react'
import { formatCost } from '../api'

/**
 * Sidebar vertical — desktop (≥900px) sempre visível (colapsável),
 * mobile: overlay deslizante quando state.sidebarOpen === true.
 */
export default function Sidebar() {
  const { state, dispatch } = useApp()
  const {
    theme, tabs, tabOrder, activeKey, usageData,
    sseDisconnected, sidebarCollapsed, sidebarWidth, sidebarOpen,
  } = state
  const { screen, badge, goChat, goOverview, newTab, openMenu } = useNav()
  const activePipelineCount = Object.values(tabs || {}).filter(t => t?.pipeline?.active).length
  const dragging = useRef(false)
  const sidebarRef = useRef(null)

  const collapsed = sidebarCollapsed
  // eslint-disable-next-line no-unused-vars
  const toggleCollapse = () => dispatch({ type: 'SET_SIDEBAR' })
  const closeMobile = () => dispatch({ type: 'SIDEBAR_CLOSE' })
  const toggleTheme = () =>
    dispatch({ type: 'SET_THEME', theme: theme === 'light' ? 'dark' : 'light' })

  // eslint-disable-next-line no-unused-vars
  const activeTab = activeKey ? tabs[activeKey] : null

  // Fecha o sidebar mobile ao clicar no backdrop ou pressionar Escape
  useEffect(() => {
    if (!sidebarOpen) return
    function onKey(e) { if (e.key === 'Escape') closeMobile() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [sidebarOpen]) // eslint-disable-line react-hooks/exhaustive-deps

  // ── Resize por arraste da borda direita (desktop) ──────────────────────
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
    closeMobile()
  }

  function tabDot(tb, isActive) {
    if (tb.busy) return 'bg-emerald-400'
    if (tb.unread && !isActive) return 'bg-emerald-400'
    if (tb.permId && !isActive) return 'bg-amber-400'
    return isActive ? 'bg-zinc-500' : 'bg-zinc-700'
  }

  // ── Conteúdo do sidebar (compartilhado desktop/mobile) ─────────────────
  const content = (
    <div
      ref={sidebarRef}
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        background: 'rgb(9 9 11)',
        borderRight: '1px solid rgb(39 39 42)',
        width: collapsed ? 0 : sidebarWidth,
        minWidth: collapsed ? 0 : 180,
        transition: 'width 0.2s ease',
        position: 'relative',
        overflow: 'hidden',
      }}
    >
      {/* ── Header ──────────────────────────────────────────────────── */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          padding: '12px 10px',
          borderBottom: '1px solid rgb(39 39 42)',
          flexShrink: 0,
        }}
      >
        {/* Logo */}
        <span style={{ fontSize: 18, flexShrink: 0, color: 'rgb(249 115 22)' }}>◆</span>
        {!collapsed && (
          <span style={{ flex: 1, fontWeight: 600, fontSize: 14, color: 'rgb(228 228 231)' }}>
            Claude
          </span>
        )}
        {/* Status de conexão */}
        {!collapsed && (
          <span
            style={{
              width: 7, height: 7, borderRadius: '50%', flexShrink: 0,
              background: sseDisconnected ? 'rgb(248 113 113)' : 'rgb(52 211 153)',
            }}
            title={sseDisconnected ? 'Desconectado' : 'Conectado'}
          />
        )}
      </div>

      {/* ── Navegação ───────────────────────────────────────────────── */}
      <nav style={{ display: 'flex', flexDirection: 'column', gap: 2, padding: '8px 6px', flexShrink: 0 }}>
        {[
          { icon: <MessageSquare size={16} />, label: 'Chat', action: () => { goChat(); closeMobile() }, active: screen === 'chat', disabled: !activeKey, tip: 'Conversa ativa' },
          { icon: <LayoutGrid size={16} />, label: 'Abas', action: () => { goOverview(); closeMobile() }, active: screen === 'overview', badge, tip: 'Todas as abas' },
          { icon: <Plus size={16} />, label: 'Nova', action: () => { newTab(); closeMobile() }, active: false, tip: withShortcut('Nova aba', 'newTab') },
          { icon: <Terminal size={16} />, label: 'Terminal', action: () => { dispatch({ type: 'SET_SCREEN', screen: 'terminal' }); closeMobile() }, active: screen === 'terminal', disabled: !activeKey, tip: 'Terminal do projeto', badgeCount: 0 },
          { icon: <Factory size={16} />, label: 'Produção', action: () => { dispatch({ type: 'SET_SCREEN', screen: 'pipeline_manager' }); closeMobile() }, active: screen === 'pipeline_manager', badgeCount: activePipelineCount, tip: 'Linha de Produção' },
        ].map(({ icon, label, action, active: isActive, disabled, badge: hasBadge, badgeCount, tip }) => (
          <button
            key={label}
            onClick={action}
            disabled={disabled}
            title={tip}
            style={{
              display: 'flex', alignItems: 'center', gap: 10,
              padding: collapsed ? '8px' : '7px 10px',
              borderRadius: 8, cursor: disabled ? 'default' : 'pointer',
              background: isActive ? 'rgb(39 39 42)' : 'transparent',
              border: 'none', width: '100%', textAlign: 'left',
              color: isActive ? 'rgb(228 228 231)' : 'rgb(113 113 122)',
              fontSize: 13, fontWeight: isActive ? 500 : 400,
              justifyContent: collapsed ? 'center' : 'flex-start',
              opacity: disabled ? 0.4 : 1,
              position: 'relative',
              transition: 'background 0.15s, color 0.15s',
            }}
            className={`${!disabled ? 'hover:text-zinc-200 hover:bg-zinc-900' : ''}`}
          >
            <span style={{ flexShrink: 0 }}>{icon}</span>
            {!collapsed && <span style={{ flex: 1 }}>{label}</span>}
            {/* Badge */}
            {(typeof badgeCount === 'number' && badgeCount > 0) && (
              <span style={{
                fontSize: 10, minWidth: 16, height: 16, borderRadius: 8,
                background: 'rgb(245 158 11)', color: '#000', fontWeight: 700,
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                padding: '0 4px', lineHeight: 1,
              }}>
                {badgeCount}
              </span>
            )}
            {hasBadge && !(typeof badgeCount === 'number' && badgeCount > 0) && (
              <span style={{
                width: 6, height: 6, borderRadius: '50%',
                background: 'rgb(245 158 11)', flexShrink: 0,
              }} />
            )}
          </button>
        ))}
      </nav>

      {/* ── Lista de abas abertas ────────────────────────────────────── */}
      {!collapsed && tabOrder.length > 0 && (
        <div style={{ flex: 1, overflowY: 'auto', borderTop: '1px solid rgb(39 39 42)', padding: '8px 6px', display: 'flex', flexDirection: 'column', gap: 1 }}>
          <div style={{ fontSize: 11, color: 'rgb(63 63 70)', fontWeight: 600, padding: '4px 6px 6px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Abas abertas
          </div>
          {tabOrder.map(key => {
            const tb = tabs[key]
            if (!tb) return null
            const isActive = key === activeKey
            const cost = (usageData.tab_usd || {})[key]
            const dot = tabDot(tb, isActive)
            return (
              <button
                key={key}
                onClick={() => switchTo(key)}
                title={tb.path || tb.name}
                style={{
                  display: 'flex', alignItems: 'center', gap: 8,
                  padding: '6px 8px', borderRadius: 7, cursor: 'pointer',
                  background: isActive ? 'rgb(39 39 42)' : 'transparent',
                  border: 'none', width: '100%', textAlign: 'left',
                  color: isActive ? 'rgb(228 228 231)' : 'rgb(113 113 122)',
                  fontSize: 13, transition: 'background 0.15s, color 0.15s',
                }}
                className={!isActive ? 'hover:bg-zinc-900 hover:text-zinc-300' : ''}
              >
                <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${dot}`} style={{ width: 6, height: 6, borderRadius: '50%', flexShrink: 0 }} />
                <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {tb.busy ? '⏳ ' : tb.unread && !isActive ? '🟢 ' : tb.permId && !isActive ? '⚠ ' : ''}
                  {tb.name}
                </span>
                {cost > 0 && (
                  <span style={{ fontSize: 10, color: 'rgb(82 82 91)', flexShrink: 0 }}>
                    {formatCost(cost)}
                  </span>
                )}
              </button>
            )
          })}
        </div>
      )}
      {collapsed && <div style={{ flex: 1 }} />}

      {/* ── Rodapé: menu + tema ─────────────────────────────────────── */}
      <div style={{ borderTop: '1px solid rgb(39 39 42)', padding: '8px 6px', display: 'flex', flexDirection: 'column', gap: 2, flexShrink: 0 }}>
        {[
          { icon: <Settings size={16} />, label: 'Settings', action: () => { dispatch({ type: 'SET_SCREEN', screen: 'settings' }); closeMobile() }, tip: 'Configurações' },
          { icon: <Menu size={16} />, label: 'Menu', action: () => { openMenu(); closeMobile() }, tip: 'Menu global' },
          { icon: theme === 'light' ? <Moon size={16} /> : <Sun size={16} />, label: theme === 'light' ? 'Tema escuro' : 'Tema claro', action: toggleTheme, tip: 'Alternar tema' },
        ].map(({ icon, label, action, tip }) => (
          <button
            key={label}
            onClick={action}
            title={tip}
            style={{
              display: 'flex', alignItems: 'center', gap: 10,
              padding: collapsed ? '8px' : '7px 10px',
              borderRadius: 8, cursor: 'pointer',
              background: 'transparent', border: 'none', width: '100%',
              color: 'rgb(82 82 91)', fontSize: 13,
              justifyContent: collapsed ? 'center' : 'flex-start',
              transition: 'color 0.15s',
            }}
            className="hover:text-zinc-300"
          >
            <span style={{ flexShrink: 0 }}>{icon}</span>
            {!collapsed && <span>{label}</span>}
          </button>
        ))}
      </div>

      {/* Handle de resize (só desktop expandida) */}
      {!collapsed && (
        <div
          className="sb-resize"
          onMouseDown={onDragStart}
          title="Arraste para redimensionar"
        />
      )}
    </div>
  )

  // ── Desktop: sidebar estática (CSS a controla via @media 900px) ────────
  // ── Mobile: overlay quando sidebarOpen === true ────────────────────────
  return (
    <>
      {/* Versão desktop — sempre na árvore, CSS cuida de exibir/ocultar */}
      <aside className={'sidebar' + (collapsed ? ' collapsed' : '')} style={collapsed ? undefined : { width: sidebarWidth + 'px' }}>
        {content}
      </aside>

      {/* Versão mobile — overlay quando aberto */}
      {sidebarOpen && (
        <>
          {/* Backdrop */}
          <div
            onClick={closeMobile}
            style={{
              position: 'fixed', inset: 0, zIndex: 48,
              background: 'rgba(0,0,0,0.6)',
            }}
          />
          {/* Painel lateral */}
          <div
            style={{
              position: 'fixed', left: 0, top: 0, bottom: 0, zIndex: 49,
              width: Math.min(sidebarWidth, 280),
              display: 'flex', flexDirection: 'column',
              boxShadow: '4px 0 24px rgba(0,0,0,0.5)',
            }}
          >
            {content}
          </div>
        </>
      )}
    </>
  )
}
