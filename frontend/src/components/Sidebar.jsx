import React, { useRef, useEffect, useState } from 'react'
import { useApp } from '../context/AppContext'
import useNav from '../hooks/useNav'
import useTabActions from '../hooks/useTabActions'
import { withShortcut } from '../hooks/shortcuts'
import { MessageSquare, LayoutGrid, Plus, Terminal, Factory, Settings, Sun, Moon, Menu, Search, X, ChevronDown, ChevronRight, GripVertical, Pencil, Trash2 } from 'lucide-react'
import { formatCost, api } from '../api'

/**
 * Sidebar vertical — desktop (≥900px) sempre visível (colapsável),
 * mobile: overlay deslizante quando state.sidebarOpen === true.
 */
export default function Sidebar() {
  const { state, dispatch } = useApp()
  const {
    theme, tabs, tabOrder, activeKey, usageData,
    sseDisconnected, sidebarCollapsed, sidebarWidth, sidebarOpen,
    tabGroups = {}, tabGroupAssign = {}, tabGroupOrder = [], collapsedGroups = [],
  } = state
  const { screen, badge, goChat, goOverview, newTab, openMenu } = useNav()
  const { closeTab, duplicateTab } = useTabActions()
  const activePipelineCount = Object.values(tabs || {}).filter(t => t?.pipeline?.active).length
  const dragging = useRef(false)
  const sidebarRef = useRef(null)

  // ── Busca e criação de grupo ───────────────────────────────────────────
  const [search, setSearch] = useState('')
  const [creatingGroup, setCreatingGroup] = useState(false)
  const [newGroupName, setNewGroupName] = useState('')
  const newGroupInputRef = useRef(null)

  // ── Renomear grupo inline ──────────────────────────────────────────────
  const [renamingGroupId, setRenamingGroupId] = useState(null)
  const [renameValue, setRenameValue] = useState('')
  const renameInputRef = useRef(null)

  const startRename = (gid, currentName, e) => {
    e?.preventDefault()
    e?.stopPropagation()
    setRenamingGroupId(gid)
    setRenameValue(currentName)
    setTimeout(() => { renameInputRef.current?.focus(); renameInputRef.current?.select() }, 30)
  }

  const commitRename = (gid) => {
    const name = renameValue.trim()
    if (name) dispatch({ type: 'GROUP_RENAME', groupId: gid, name })
    setRenamingGroupId(null)
  }

  // ── Hover nos grupos ───────────────────────────────────────────────────
  const [hoveredGroupId, setHoveredGroupId] = useState(null)

  // ── Drag-and-drop: reordenar GRUPOS ───────────────────────────────────
  const [dragGroupId, setDragGroupId] = useState(null)
  const [dragOverGroupId, setDragOverGroupId] = useState(null)

  const onGroupDragStart = (e, gid) => {
    setDragGroupId(gid)
    e.dataTransfer.effectAllowed = 'move'
    e.dataTransfer.setData('text/plain', 'grp:' + gid)
  }

  const onGroupDragOver = (e, gid) => {
    e.preventDefault()
    if (gid !== dragGroupId) setDragOverGroupId(gid)
  }

  const onGroupDrop = (e, targetGid) => {
    e.preventDefault()
    if (!dragGroupId || dragGroupId === targetGid) {
      setDragGroupId(null); setDragOverGroupId(null); return
    }
    const newOrder = [...tabGroupOrder]
    const from = newOrder.indexOf(dragGroupId)
    const to = newOrder.indexOf(targetGid)
    if (from < 0 || to < 0) { setDragGroupId(null); setDragOverGroupId(null); return }
    newOrder.splice(from, 1)
    newOrder.splice(to, 0, dragGroupId)
    dispatch({ type: 'GROUP_REORDER', tabGroupOrder: newOrder })
    setDragGroupId(null); setDragOverGroupId(null)
  }

  const onGroupDragEnd = () => {
    setDragGroupId(null); setDragOverGroupId(null)
  }

  // ── Drag-and-drop: reordenar ABAS ─────────────────────────────────────
  const [dragTabKey, setDragTabKey] = useState(null)
  const [dragOverTabKey, setDragOverTabKey] = useState(null)

  const onTabDragStart = (e, key) => {
    e.stopPropagation()
    setDragTabKey(key)
    e.dataTransfer.effectAllowed = 'move'
    e.dataTransfer.setData('text/plain', 'tab:' + key)
  }

  const onTabDragOver = (e, key) => {
    e.preventDefault()
    e.stopPropagation()
    if (key !== dragTabKey) setDragOverTabKey(key)
  }

  const onTabDrop = (e, targetKey) => {
    e.preventDefault()
    e.stopPropagation()
    if (!dragTabKey || dragTabKey === targetKey) {
      setDragTabKey(null); setDragOverTabKey(null); return
    }
    const newOrder = tabOrder.filter(k => k !== dragTabKey)
    const idx = newOrder.indexOf(targetKey)
    if (idx < 0) { setDragTabKey(null); setDragOverTabKey(null); return }
    newOrder.splice(idx, 0, dragTabKey)
    dispatch({ type: 'TAB_REORDER', tabOrder: newOrder })
    setDragTabKey(null); setDragOverTabKey(null)
  }

  const onTabDragEnd = () => {
    setDragTabKey(null); setDragOverTabKey(null)
  }

  // ── Hover nas abas ─────────────────────────────────────────────────────
  const [hoveredTabKey, setHoveredTabKey] = useState(null)

  // ── Menu de contexto (botão direito / long press nas abas) ─────────────
  const [ctxMenu, setCtxMenu] = useState(null) // { x, y, key }
  const longPressTimer = useRef(null)
  const longPressActive = useRef(false)
  const ctxMenuOpenedAt = useRef(0) // timestamp para ignorar eventos imediatos após abrir

  const openCtxMenu = (e, key) => {
    e.preventDefault()
    e.stopPropagation()
    ctxMenuOpenedAt.current = Date.now()
    setCtxMenu({ x: e.clientX, y: e.clientY, key })
  }

  const startLongPress = (key, touchX, touchY) => {
    longPressActive.current = false
    longPressTimer.current = setTimeout(() => {
      longPressActive.current = true
      if (navigator.vibrate) navigator.vibrate(30)
      ctxMenuOpenedAt.current = Date.now()
      setCtxMenu({ x: touchX, y: touchY, key })
    }, 500)
  }

  const cancelLongPress = () => {
    clearTimeout(longPressTimer.current)
    longPressTimer.current = null
  }

  // Fecha o menu — mas ignora eventos que chegam nos 400ms após abrir (touch sintético)
  const closeCtxMenu = () => {
    if (Date.now() - ctxMenuOpenedAt.current < 400) return
    setCtxMenu(null)
  }

  // ── Renomear aba inline ────────────────────────────────────────────────
  const [renamingTabKey, setRenamingTabKey] = useState(null)
  const [renameTabValue, setRenameTabValue] = useState('')
  const renameTabInputRef = useRef(null)

  const startTabRename = (key, e) => {
    e?.preventDefault(); e?.stopPropagation()
    closeCtxMenu()
    setRenamingTabKey(key)
    setRenameTabValue(tabs[key]?.name || '')
    setTimeout(() => { renameTabInputRef.current?.focus(); renameTabInputRef.current?.select() }, 30)
  }

  const commitTabRename = (key) => {
    const label = renameTabValue.trim()
    if (label) api('/api/rename', { key, label }).catch(() => {})
    setRenamingTabKey(null)
  }

  useEffect(() => {
    if (!ctxMenu) return
    const close = () => closeCtxMenu()
    window.addEventListener('mousedown', close)
    window.addEventListener('keydown', e => { if (e.key === 'Escape') close() })
    return () => {
      window.removeEventListener('mousedown', close)
      window.removeEventListener('keydown', close)
    }
  }, [ctxMenu])

  // ── Misc ───────────────────────────────────────────────────────────────
  const collapsed = sidebarCollapsed
  // eslint-disable-next-line no-unused-vars
  const toggleCollapse = () => dispatch({ type: 'SET_SIDEBAR' })
  const closeMobile = () => dispatch({ type: 'SIDEBAR_CLOSE' })
  const toggleTheme = () =>
    dispatch({ type: 'SET_THEME', theme: theme === 'light' ? 'dark' : 'light' })

  // eslint-disable-next-line no-unused-vars
  const activeTab = activeKey ? tabs[activeKey] : null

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

  // Cor por fase do pipeline (usada no dot da aba)
  const PIPELINE_STAGE_COLOR = {
    criando_plano: '#93c5fd',
    implementando:  '#fdba74',
    testando:       '#c084fc',
    sugerindo:      '#fde68a',
    melhorias:      '#d8b4fe',
    finalizado:     '#86efac',
  }

  function tabDotStyle(tb, isActive) {
    if (tb.busy) return { cls: 'bg-emerald-400', color: null }
    if (tb.pipeline?.active && tb.pipeline?.stage) {
      const c = PIPELINE_STAGE_COLOR[tb.pipeline.stage]
      if (c) return { cls: '', color: c }
    }
    if (tb.unread && !isActive) return { cls: 'bg-emerald-400', color: null }
    if (tb.permId && !isActive) return { cls: 'bg-amber-400', color: null }
    return { cls: isActive ? 'bg-zinc-500' : 'bg-zinc-700', color: null }
  }

  // ── Render de uma linha de aba (reutilizado em grouped e ungrouped) ────
  function renderTab(key, { indented = false, groupColor = null } = {}) {
    const tb = tabs[key]
    if (!tb) return null
    const isActive = key === activeKey
    const cost = (usageData.tab_usd || {})[key]
    const { cls: dotCls, color: dotColor } = tabDotStyle(tb, isActive)
    const isHov = hoveredTabKey === key
    const isDragging = dragTabKey === key
    const isDragOver = dragOverTabKey === key && dragTabKey !== key

    return (
      <div
        key={key}
        draggable
        onDragStart={e => onTabDragStart(e, key)}
        onDragOver={e => onTabDragOver(e, key)}
        onDrop={e => onTabDrop(e, key)}
        onDragEnd={onTabDragEnd}
        onMouseEnter={() => setHoveredTabKey(key)}
        onMouseLeave={() => setHoveredTabKey(null)}
        onContextMenu={e => openCtxMenu(e, key)}
        onTouchStart={e => {
          const t = e.touches[0]
          startLongPress(key, t.clientX, t.clientY)
        }}
        onTouchEnd={e => {
          cancelLongPress()
          // Se foi long press, bloqueia o clique/mousedown sintético do browser
          if (longPressActive.current) {
            e.preventDefault()
            e.stopPropagation()
            longPressActive.current = false
          }
        }}
        onTouchMove={() => cancelLongPress()}
        style={{
          position: 'relative',
          opacity: isDragging ? 0.4 : 1,
          transition: 'opacity 0.15s',
        }}
      >
        {/* Indicador de drop */}
        {isDragOver && (
          <div style={{ height: 2, background: groupColor || 'rgb(113 113 122)', borderRadius: 2, margin: '1px 4px' }} />
        )}
        <div
          onClick={() => switchTo(key)}
          title={tb.path || tb.name}
          style={{
            display: 'flex', alignItems: 'center', gap: indented ? 7 : 8,
            padding: indented ? '5px 6px 5px 20px' : '6px 6px',
            borderRadius: 7, cursor: 'pointer',
            background: isActive ? 'rgb(39 39 42)' : isHov ? 'rgb(24 24 27)' : 'transparent',
            color: isActive ? 'rgb(228 228 231)' : 'rgb(113 113 122)',
            fontSize: indented ? 12 : 13,
            transition: 'background 0.15s, color 0.15s',
            borderLeft: indented && groupColor ? `2px solid ${groupColor}` : undefined,
            marginLeft: indented ? 8 : 0,
            boxSizing: 'border-box',
          }}
        >
          <span
            className={`shrink-0 rounded-full ${dotCls}`}
            style={{ width: indented ? 5 : 6, height: indented ? 5 : 6, flexShrink: 0, ...(dotColor ? { background: dotColor } : {}) }}
          />
          {renamingTabKey === key ? (
            <input
              ref={renameTabInputRef}
              value={renameTabValue}
              onChange={e => setRenameTabValue(e.target.value)}
              onClick={e => e.stopPropagation()}
              onKeyDown={e => {
                e.stopPropagation()
                if (e.key === 'Enter') commitTabRename(key)
                if (e.key === 'Escape') setRenamingTabKey(null)
              }}
              onBlur={() => commitTabRename(key)}
              style={{
                flex: 1, background: 'rgb(39 39 42)', border: '1px solid rgb(82 82 91)',
                borderRadius: 4, padding: '1px 5px', fontSize: 12, color: 'rgb(228 228 231)',
                outline: 'none', minWidth: 0,
              }}
            />
          ) : (
            <span
              onDoubleClick={e => { e.stopPropagation(); startTabRename(key, e) }}
              style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', cursor: 'text' }}
            >
              {tb.busy ? '⏳ ' : tb.unread && !isActive ? '🟢 ' : tb.permId && !isActive ? '⚠ ' : ''}
              {tb.name}
            </span>
          )}
          {/* Custo */}
          {cost > 0 && (
            <span style={{ fontSize: 10, color: 'rgb(82 82 91)', flexShrink: 0 }}>{formatCost(cost)}</span>
          )}
        </div>
      </div>
    )
  }

  // ── Menu de contexto das abas ──────────────────────────────────────────
  const ctxTabKey = ctxMenu?.key
  const ctxTab = ctxTabKey ? tabs[ctxTabKey] : null
  const ctxCurrentGroup = ctxTabKey ? tabGroupAssign[ctxTabKey] : null
  const hasGroups = tabGroupOrder.some(gid => tabGroups[gid])

  const ctxMenuEl = ctxMenu && ctxTab && (
    <div
      onMouseDown={e => e.stopPropagation()}
      style={{
        position: 'fixed', zIndex: 9999,
        left: Math.min(ctxMenu.x, window.innerWidth - 200),
        top: Math.min(ctxMenu.y, window.innerHeight - 250),
        width: 190,
        background: 'rgb(24 24 27)',
        border: '1px solid rgb(63 63 70)',
        borderRadius: 8,
        padding: '4px 0',
        boxShadow: '0 8px 24px rgba(0,0,0,0.5)',
        fontSize: 12,
      }}
    >
      {/* Nome da aba */}
      <div style={{ padding: '5px 12px 6px', color: 'rgb(82 82 91)', fontSize: 11, borderBottom: '1px solid rgb(39 39 42)', marginBottom: 3, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
        {ctxTab.name}
      </div>

      {/* Mover para grupo */}
      {hasGroups && (
        <>
          <div style={{ padding: '3px 12px 2px', fontSize: 10, color: 'rgb(63 63 70)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Mover para grupo</div>
          {tabGroupOrder.filter(gid => tabGroups[gid]).map(gid => {
            const g = tabGroups[gid]
            const isCurrent = ctxCurrentGroup === gid
            return (
              <button
                key={gid}
                onClick={() => {
                  dispatch({ type: 'GROUP_ASSIGN_TAB', tabKey: ctxTabKey, groupId: isCurrent ? null : gid })
                  closeCtxMenu()
                }}
                style={{
                  display: 'flex', alignItems: 'center', gap: 8,
                  width: '100%', padding: '6px 12px', background: 'none', border: 'none',
                  cursor: 'pointer', textAlign: 'left', color: isCurrent ? 'rgb(228 228 231)' : 'rgb(161 161 170)',
                  fontSize: 12,
                }}
                className="hover:bg-zinc-800"
              >
                <span style={{ width: 8, height: 8, borderRadius: '50%', background: g.color, flexShrink: 0 }} />
                <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{g.name}</span>
                {isCurrent && <span style={{ fontSize: 10, color: 'rgb(82 82 91)' }}>✓ atual</span>}
              </button>
            )
          })}
          {/* Remover do grupo */}
          {ctxCurrentGroup && (
            <button
              onClick={() => {
                const prevGroupId = ctxCurrentGroup
                dispatch({ type: 'GROUP_ASSIGN_TAB', tabKey: ctxTabKey, groupId: null })
                dispatch({
                  type: 'SET_FLASH',
                  flash: {
                    text: 'Aba removida do grupo',
                    duration: 4000,
                    action: {
                      label: 'Desfazer',
                      fn: () => dispatch({ type: 'GROUP_ASSIGN_TAB', tabKey: ctxTabKey, groupId: prevGroupId }),
                    },
                  },
                })
                closeCtxMenu()
              }}
              style={{ display: 'flex', alignItems: 'center', gap: 8, width: '100%', padding: '6px 12px', background: 'none', border: 'none', cursor: 'pointer', textAlign: 'left', color: 'rgb(161 161 170)', fontSize: 12 }}
              className="hover:bg-zinc-800"
            >
              <span style={{ width: 8, height: 8, borderRadius: '50%', background: 'rgb(63 63 70)', flexShrink: 0 }} />
              Remover do grupo
            </button>
          )}
          <div style={{ height: 1, background: 'rgb(39 39 42)', margin: '3px 0' }} />
        </>
      )}

      {/* Novo grupo com esta aba */}
      <button
        onClick={() => {
          const name = prompt('Nome do novo grupo:')
          if (!name?.trim()) return
          const groupId = 'grp_' + Math.random().toString(36).slice(2, 8)
          dispatch({ type: 'GROUP_CREATE', groupId, name: name.trim(), tabKey: ctxTabKey })
          closeCtxMenu()
        }}
        style={{ display: 'flex', alignItems: 'center', gap: 8, width: '100%', padding: '6px 12px', background: 'none', border: 'none', cursor: 'pointer', textAlign: 'left', color: 'rgb(161 161 170)', fontSize: 12 }}
        className="hover:bg-zinc-800"
      >
        <Plus size={12} />
        Criar novo grupo
      </button>

      {/* Duplicar aba */}
      <button
        onClick={() => { duplicateTab(ctxTabKey); closeCtxMenu() }}
        style={{ display: 'flex', alignItems: 'center', gap: 8, width: '100%', padding: '6px 12px', background: 'none', border: 'none', cursor: 'pointer', textAlign: 'left', color: 'rgb(161 161 170)', fontSize: 12 }}
        className="hover:bg-zinc-800"
      >
        <Plus size={12} />
        Duplicar aba
      </button>

      {/* Renomear aba */}
      <button
        onClick={e => startTabRename(ctxTabKey, e)}
        style={{ display: 'flex', alignItems: 'center', gap: 8, width: '100%', padding: '6px 12px', background: 'none', border: 'none', cursor: 'pointer', textAlign: 'left', color: 'rgb(161 161 170)', fontSize: 12 }}
        className="hover:bg-zinc-800"
      >
        <Pencil size={12} />
        Renomear aba
      </button>

      <div style={{ height: 1, background: 'rgb(39 39 42)', margin: '3px 0' }} />

      {/* Fechar aba */}
      <button
        onClick={() => { closeTab(ctxTabKey); closeCtxMenu() }}
        style={{ display: 'flex', alignItems: 'center', gap: 8, width: '100%', padding: '6px 12px', background: 'none', border: 'none', cursor: 'pointer', textAlign: 'left', color: 'rgb(248 113 113)', fontSize: 12 }}
        className="hover:bg-zinc-800"
      >
        <X size={12} />
        Fechar aba
      </button>
    </div>
  )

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
        <span style={{ fontSize: 18, flexShrink: 0 }}>🪐</span>
        {!collapsed && (
          <span style={{ flex: 1, fontWeight: 700, fontSize: 14, color: 'rgb(228 228 231)', letterSpacing: '0.03em' }}>
            Órbita
          </span>
        )}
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

      {/* ── Lista de abas abertas com busca e grupos ─────────────────── */}
      {!collapsed && tabOrder.length > 0 && (
        <div style={{ flex: 1, overflowY: 'auto', borderTop: '1px solid rgb(39 39 42)', padding: '8px 6px', display: 'flex', flexDirection: 'column', gap: 2 }}>

          {/* Campo de busca */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 5, padding: '5px 8px', background: 'rgb(24 24 27)', borderRadius: 8, border: '1px solid rgb(39 39 42)', marginBottom: 4, flexShrink: 0 }}>
            <Search size={12} style={{ color: 'rgb(82 82 91)', flexShrink: 0 }} />
            <input
              value={search}
              onChange={e => setSearch(e.target.value)}
              placeholder="Buscar aba ou grupo…"
              style={{ flex: 1, background: 'transparent', border: 'none', outline: 'none', fontSize: 12, color: 'rgb(228 228 231)', minWidth: 0 }}
            />
            {search && (
              <button
                onClick={() => setSearch('')}
                style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'rgb(82 82 91)', padding: 0, display: 'flex', flexShrink: 0 }}
              >
                <X size={11} />
              </button>
            )}
          </div>

          {/* ── Seção de grupos ────────────────────────────────────── */}
          <div style={{ flexShrink: 0 }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '2px 6px 4px' }}>
              <span style={{ fontSize: 11, color: 'rgb(63 63 70)', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.05em' }}>Grupos</span>
              <button
                onClick={() => { setCreatingGroup(true); setTimeout(() => newGroupInputRef.current?.focus(), 50) }}
                title="Criar novo grupo"
                style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'rgb(82 82 91)', padding: '2px 4px', borderRadius: 4, display: 'flex', alignItems: 'center' }}
                className="hover:text-zinc-300 hover:bg-zinc-800"
              >
                <Plus size={13} />
              </button>
            </div>

            {/* Input inline para criar grupo */}
            {creatingGroup && (
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '5px 8px', background: 'rgb(24 24 27)', borderRadius: 7, border: '1px solid rgb(63 63 70)', marginBottom: 4 }}>
                <input
                  ref={newGroupInputRef}
                  value={newGroupName}
                  onChange={e => setNewGroupName(e.target.value)}
                  placeholder="Nome do grupo…"
                  style={{ flex: 1, background: 'transparent', border: 'none', outline: 'none', fontSize: 12, color: 'rgb(228 228 231)' }}
                  onKeyDown={e => {
                    if (e.key === 'Enter') {
                      const name = newGroupName.trim() || 'Novo grupo'
                      const groupId = 'grp_' + Math.random().toString(36).slice(2, 8)
                      dispatch({ type: 'GROUP_CREATE', groupId, name })
                      setCreatingGroup(false)
                      setNewGroupName('')
                    }
                    if (e.key === 'Escape') { setCreatingGroup(false); setNewGroupName('') }
                  }}
                  onBlur={() => { setCreatingGroup(false); setNewGroupName('') }}
                />
                <button
                  onMouseDown={e => {
                    e.preventDefault()
                    const name = newGroupName.trim() || 'Novo grupo'
                    const groupId = 'grp_' + Math.random().toString(36).slice(2, 8)
                    dispatch({ type: 'GROUP_CREATE', groupId, name })
                    setCreatingGroup(false)
                    setNewGroupName('')
                  }}
                  style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'rgb(34 197 94)', padding: 0, fontSize: 14 }}
                >✓</button>
              </div>
            )}

            {/* Lista de grupos */}
            {(() => {
              const tabMatchesQuery = (key, query) => {
                if (!query) return true
                const tab = tabs[key]
                if (!tab) return false
                if ((tab.name || '').toLowerCase().includes(query)) return true
                return (tab.items || []).some(item =>
                  typeof item.text === 'string' && item.text.toLowerCase().includes(query)
                )
              }
              return tabGroupOrder.filter(gid => tabGroups[gid]).map(gid => {
              const group = tabGroups[gid]
              const groupKeys = tabOrder.filter(k => tabGroupAssign[k] === gid)
              const query = search.toLowerCase()
              const groupMatchesSearch = !query || group.name.toLowerCase().includes(query) || groupKeys.some(k => tabMatchesQuery(k, query))
              if (!groupMatchesSearch) return null
              const filteredGroupKeys = query
                ? groupKeys.filter(k => tabMatchesQuery(k, query) || group.name.toLowerCase().includes(query))
                : groupKeys
              const isCollapsed = collapsedGroups.includes(gid)
              const isDraggingOver = dragOverGroupId === gid && dragGroupId !== gid
              const isBeingDragged = dragGroupId === gid
              const isHovered = hoveredGroupId === gid
              return (
                <div
                  key={gid}
                  style={{ marginBottom: 2, opacity: isBeingDragged ? 0.4 : 1, transition: 'opacity 0.15s' }}
                  onDragOver={e => onGroupDragOver(e, gid)}
                  onDrop={e => onGroupDrop(e, gid)}
                  onDragEnd={onGroupDragEnd}
                >
                  {isDraggingOver && (
                    <div style={{ height: 2, background: group.color, borderRadius: 2, margin: '2px 4px' }} />
                  )}
                  {/* Header do grupo */}
                  <div
                    onMouseEnter={() => setHoveredGroupId(gid)}
                    onMouseLeave={() => setHoveredGroupId(null)}
                    style={{
                      display: 'flex', alignItems: 'center', gap: 4,
                      width: '100%', padding: '5px 4px 5px 2px', borderRadius: 7,
                      color: 'rgb(161 161 170)', fontSize: 12, fontWeight: 500,
                      background: isHovered ? 'rgb(24 24 27)' : 'transparent',
                      transition: 'background 0.15s',
                    }}
                  >
                    {/* Handle arrastar grupo */}
                    <span
                      draggable
                      onDragStart={e => onGroupDragStart(e, gid)}
                      title="Arrastar para reordenar"
                      style={{
                        cursor: 'grab', color: 'rgb(82 82 91)', flexShrink: 0,
                        display: 'flex', alignItems: 'center', padding: '0 2px',
                        opacity: isHovered ? 1 : 0, transition: 'opacity 0.15s',
                      }}
                    >
                      <GripVertical size={12} />
                    </span>

                    <button
                      onClick={() => dispatch({ type: 'GROUP_TOGGLE_COLLAPSE', groupId: gid })}
                      style={{ display: 'flex', alignItems: 'center', gap: 5, flex: 1, background: 'none', border: 'none', cursor: 'pointer', color: 'inherit', textAlign: 'left', minWidth: 0, padding: 0 }}
                    >
                      <span style={{ width: 8, height: 8, borderRadius: '50%', background: group.color, flexShrink: 0 }} />
                      {renamingGroupId === gid ? (
                        <input
                          ref={renameInputRef}
                          value={renameValue}
                          onChange={e => setRenameValue(e.target.value)}
                          onClick={e => e.stopPropagation()}
                          onKeyDown={e => {
                            e.stopPropagation()
                            if (e.key === 'Enter') commitRename(gid)
                            if (e.key === 'Escape') setRenamingGroupId(null)
                          }}
                          onBlur={() => commitRename(gid)}
                          style={{
                            flex: 1, background: 'rgb(39 39 42)', border: '1px solid rgb(82 82 91)',
                            borderRadius: 4, padding: '1px 5px', fontSize: 12, color: 'rgb(228 228 231)',
                            outline: 'none', minWidth: 0,
                          }}
                        />
                      ) : (
                        <span
                          onDoubleClick={e => startRename(gid, group.name, e)}
                          title="Duplo clique para renomear"
                          style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
                        >
                          {group.name}
                        </span>
                      )}
                      {groupKeys.length === 0
                        ? <span style={{ fontSize: 10, color: 'rgb(63 63 70)', flexShrink: 0, fontStyle: 'italic' }}>vazio</span>
                        : <span style={{ fontSize: 10, color: 'rgb(82 82 91)', flexShrink: 0 }}>{groupKeys.length}</span>
                      }
                      {isCollapsed
                        ? <ChevronRight size={12} style={{ color: 'rgb(82 82 91)', flexShrink: 0 }} />
                        : <ChevronDown size={12} style={{ color: 'rgb(82 82 91)', flexShrink: 0 }} />
                      }
                    </button>

                    {/* Ações do grupo no hover */}
                    {isHovered && (
                      <span style={{ display: 'flex', gap: 2, flexShrink: 0 }}>
                        <button
                          onClick={e => { e.stopPropagation(); dispatch({ type: 'SET_PENDING_NEW_GROUP', groupId: gid }); newTab() }}
                          title="Nova aba neste grupo"
                          style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'rgb(161 161 170)', padding: '2px 3px', borderRadius: 4, display: 'flex', alignItems: 'center' }}
                        >
                          <Plus size={11} />
                        </button>
                        <button
                          onClick={e => startRename(gid, group.name, e)}
                          title="Renomear"
                          style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'rgb(161 161 170)', padding: '2px 3px', borderRadius: 4, display: 'flex', alignItems: 'center' }}
                        >
                          <Pencil size={11} />
                        </button>
                        <button
                          onClick={e => { e.stopPropagation(); if (window.confirm(`Excluir grupo "${group.name}"?`)) dispatch({ type: 'GROUP_DELETE', groupId: gid }) }}
                          title="Excluir grupo"
                          style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'rgb(161 161 170)', padding: '2px 3px', borderRadius: 4, display: 'flex', alignItems: 'center' }}
                        >
                          <Trash2 size={11} />
                        </button>
                      </span>
                    )}
                  </div>

                  {/* Abas do grupo */}
                  {!isCollapsed && filteredGroupKeys.map(key => renderTab(key, { indented: true, groupColor: group.color }))}
                </div>
              )
            })
            })()}

            {tabGroupOrder.filter(gid => tabGroups[gid]).length === 0 && !creatingGroup && (
              <div style={{ padding: '4px 8px 6px', fontSize: 11, color: 'rgb(63 63 70)', fontStyle: 'italic' }}>
                Nenhum grupo ainda
              </div>
            )}
          </div>

          {/* ── Abas sem grupo ─────────────────────────────────────── */}
          {(() => {
            const query = search.toLowerCase()
            const tabMatchesQuery = (key) => {
              if (!query) return true
              const tab = tabs[key]
              if (!tab) return false
              if ((tab.name || '').toLowerCase().includes(query)) return true
              return (tab.items || []).some(item =>
                typeof item.text === 'string' && item.text.toLowerCase().includes(query)
              )
            }
            const ungroupedKeys = tabOrder.filter(k => {
              const gid = tabGroupAssign[k]
              if (gid && tabGroups[gid]) return false
              if (query && !tabMatchesQuery(k)) return false
              return true
            })
            if (ungroupedKeys.length === 0) return null
            return (
              <>
                <div style={{ fontSize: 11, color: 'rgb(63 63 70)', fontWeight: 600, padding: '6px 6px 4px', textTransform: 'uppercase', letterSpacing: '0.05em', flexShrink: 0 }}>
                  {hasGroups ? 'Sem grupo' : 'Abas abertas'}
                </div>
                {ungroupedKeys.map(key => renderTab(key))}
              </>
            )
          })()}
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

      {/* Handle de resize */}
      {!collapsed && (
        <div
          className="sb-resize"
          onMouseDown={onDragStart}
          title="Arraste para redimensionar"
        />
      )}
    </div>
  )

  return (
    <>
      {/* Versão desktop */}
      <aside className={'sidebar' + (collapsed ? ' collapsed' : '')} style={collapsed ? undefined : { width: sidebarWidth + 'px' }}>
        {content}
      </aside>

      {/* Versão mobile */}
      {sidebarOpen && (
        <>
          <div
            onClick={closeMobile}
            style={{ position: 'fixed', inset: 0, zIndex: 48, background: 'rgba(0,0,0,0.6)' }}
          />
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

      {/* Menu de contexto das abas (portal fora do sidebar) */}
      {ctxMenuEl}
    </>
  )
}
