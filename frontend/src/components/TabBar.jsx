import React, { useRef, useState, useEffect, useCallback } from 'react'
import { useApp } from '../context/AppContext'
import { api, formatCost } from '../api'

function ThemeToggle() {
  const { state, dispatch } = useApp()
  return (
    <button
      className="tadd"
      title={state.theme === 'dark' ? 'Modo claro' : 'Modo escuro'}
      onClick={() => dispatch({ type: 'SET_THEME', theme: state.theme === 'dark' ? 'light' : 'dark' })}
      style={{ fontSize: '16px', padding: '9px 12px' }}
    >
      {state.theme === 'dark' ? '☀️' : '🌙'}
    </button>
  )
}

export default function TabBar() {
  const { state, dispatch } = useApp()
  const { tabs, tabOrder, activeKey, usageData, tabDrafts } = state
  const dragKey = useRef(null)
  const dragHoldTimer = useRef(null)
  const dragStartX = useRef(0)
  const dragStartY = useRef(0)
  const [editingKey, setEditingKey] = useState(null)
  const [editingValue, setEditingValue] = useState('')
  const renameInputRef = useRef(null)
  const tabbarRef = useRef(null)
  const [canScrollLeft, setCanScrollLeft] = useState(false)
  const [canScrollRight, setCanScrollRight] = useState(false)

  const updateScrollState = useCallback(() => {
    const el = tabbarRef.current
    if (!el) return
    setCanScrollLeft(el.scrollLeft > 4)
    setCanScrollRight(el.scrollLeft + el.clientWidth < el.scrollWidth - 4)
  }, [])

  useEffect(() => {
    const el = tabbarRef.current
    if (!el) return
    updateScrollState()
    el.addEventListener('scroll', updateScrollState, { passive: true })
    const ro = new ResizeObserver(updateScrollState)
    ro.observe(el)
    return () => {
      el.removeEventListener('scroll', updateScrollState)
      ro.disconnect()
    }
  }, [updateScrollState, tabOrder])

  // Auto-scroll para aba ativa
  useEffect(() => {
    if (!activeKey) return
    const el = tabbarRef.current
    if (!el) return
    const activeEl = el.querySelector(`.tab[data-key="${activeKey}"]`)
    if (activeEl) activeEl.scrollIntoView({ behavior: 'smooth', inline: 'nearest', block: 'nearest' })
  }, [activeKey])

  function scrollTabs(dir) {
    const el = tabbarRef.current
    if (!el) return
    el.scrollBy({ left: dir * 200, behavior: 'smooth' })
  }

  function startRename(k) {
    setEditingKey(k)
    setEditingValue(tabs[k]?.name || '')
    setTimeout(() => { renameInputRef.current?.select() }, 50)
  }

  function commitRename(k) {
    const tb = tabs[k]
    if (!tb) { setEditingKey(null); return }
    const label = editingValue.trim()
    api('/api/rename', { key: k, label }).catch(() => {})
    setEditingKey(null)
  }

  function cancelRename() {
    setEditingKey(null)
  }

  function switchTab(key) {
    dispatch({ type: 'SWITCH_TAB', key })
  }

  function closeTab(key) {
    const tb = tabs[key]
    if (!tb) return
    if (tb.busy && !confirm('Esta aba está ocupada (Claude trabalhando). Fechar mesmo assim?')) return
    api('/api/close', { key }).catch(() => {})
  }

  // Calcula sufixo "(2)", "(3)" para abas do mesmo projeto
  const pathKeys = {}
  tabOrder.forEach(k => {
    const p = tabs[k]?.path
    if (p) (pathKeys[p] = pathKeys[p] || []).push(k)
  })
  function displayName(k) {
    const tb = tabs[k]
    if (!tb) return ''
    const arr = pathKeys[tb.path] || []
    if (arr.length <= 1) return tb.name
    const idx = arr.indexOf(k)
    return idx === 0 ? tb.name : `${tb.name} (${idx + 1})`
  }

  function newTab() {
    dispatch({ type: 'SET_OPENING_NEW', value: true })
    dispatch({ type: 'SET_SCREEN', screen: 'picker' })
  }

  function onDragOver(overKey) {
    if (!dragKey.current || dragKey.current === overKey) return
    const newOrder = tabOrder.filter(k => k !== dragKey.current)
    const idx = newOrder.indexOf(overKey)
    newOrder.splice(idx, 0, dragKey.current)
    if (newOrder.join() !== tabOrder.join()) {
      dispatch({ type: 'TAB_REORDER', tabOrder: newOrder })
    }
  }

  function startTouchDrag(e, key) {
    const t = e.touches[0]
    dragStartX.current = t.clientX
    dragStartY.current = t.clientY
    dragHoldTimer.current = setTimeout(() => {
      dragKey.current = key
      // force re-render via a no-op dispatch — the component will re-render
      dispatch({ type: 'TAB_REORDER', tabOrder: [...tabOrder] })
      try { navigator.vibrate && navigator.vibrate(30) } catch (_) {}
    }, 250)
  }

  React.useEffect(() => {
    function handleTouchMove(e) {
      if (!dragKey.current) {
        if (dragHoldTimer.current && e.touches.length) {
          const t = e.touches[0]
          if (Math.abs(t.clientX - dragStartX.current) > 8 || Math.abs(t.clientY - dragStartY.current) > 8) {
            clearTimeout(dragHoldTimer.current)
            dragHoldTimer.current = null
          }
        }
        return
      }
      e.preventDefault()
      const t = e.touches[0]
      const tabEls = [...document.querySelectorAll('.tab')]
      let insertBefore = null
      for (const el of tabEls) {
        if (el.dataset.key === dragKey.current) continue
        const r = el.getBoundingClientRect()
        if (t.clientX < r.left + r.width / 2) { insertBefore = el.dataset.key; break }
      }
      const newOrder = tabOrder.filter(k => k !== dragKey.current)
      if (insertBefore) { newOrder.splice(newOrder.indexOf(insertBefore), 0, dragKey.current) }
      else { newOrder.push(dragKey.current) }
      if (newOrder.join() !== tabOrder.join()) {
        dispatch({ type: 'TAB_REORDER', tabOrder: newOrder })
      }
    }

    function handleTouchEnd() {
      clearTimeout(dragHoldTimer.current)
      dragHoldTimer.current = null
      if (dragKey.current) {
        dragKey.current = null
        dispatch({ type: 'TAB_REORDER', tabOrder: [...tabOrder] })
      }
    }

    document.addEventListener('touchmove', handleTouchMove, { passive: false })
    document.addEventListener('touchend', handleTouchEnd)
    return () => {
      document.removeEventListener('touchmove', handleTouchMove)
      document.removeEventListener('touchend', handleTouchEnd)
    }
  }, [tabOrder, dispatch])

  if (tabOrder.length === 0) return null

  return (
    <div className="tabbar-wrap on">
      <button
        className="tab-scroll-btn"
        onClick={() => scrollTabs(-1)}
        disabled={!canScrollLeft}
        title="Scroll para esquerda"
        aria-label="Scroll para esquerda"
      >‹</button>
      <div className="tabbar" ref={tabbarRef}>
      {tabOrder.map(k => {
        const tb = tabs[k]
        if (!tb) return null
        const isActive = k === activeKey
        const isDragging = k === dragKey.current
        const hasAlert = tb.permId && !isActive

        let cls = 'tab'
        if (isActive) cls += ' active'
        if (hasAlert) cls += ' alert'
        if (isDragging) cls += ' dragging'

        const hasDraft = !isActive && tabDrafts?.[k]

        let pre = ''
        if (tb.busy) pre = '⏳ '
        else if (tb.unread && !isActive) pre = '🟢 '
        else if (tb.permId && !isActive) pre = '⚠ '
        else if (hasDraft) pre = '✏️ '

        const tabCost = (usageData.tab_usd || {})[k]

        return (
          <div
            key={k}
            className={cls}
            data-key={k}
            draggable
            onClick={() => { if (!dragKey.current) switchTab(k) }}
            onDragStart={e => {
              dragKey.current = k
              e.dataTransfer.effectAllowed = 'move'
              setTimeout(() => dispatch({ type: 'TAB_REORDER', tabOrder: [...tabOrder] }), 0)
            }}
            onDragOver={e => { e.preventDefault(); onDragOver(k) }}
            onDrop={e => e.preventDefault()}
            onDragEnd={() => { dragKey.current = null; dispatch({ type: 'TAB_REORDER', tabOrder: [...tabOrder] }) }}
            onTouchStart={e => startTouchDrag(e, k)}
          >
            {editingKey === k ? (
              <input
                ref={renameInputRef}
                className="trename-input"
                value={editingValue}
                onChange={e => setEditingValue(e.target.value)}
                onBlur={() => commitRename(k)}
                onKeyDown={e => {
                  if (e.key === 'Enter') { e.preventDefault(); commitRename(k) }
                  if (e.key === 'Escape') cancelRename()
                }}
                onClick={e => e.stopPropagation()}
              />
            ) : (
              <span
                className="tlabel"
                onDoubleClick={e => { e.stopPropagation(); startRename(k) }}
                title="Duplo clique para renomear"
              >{pre + displayName(k)}</span>
            )}
            {tabCost > 0 && (
              <span className="tcost" title="Custo desta sessão">
                {formatCost(tabCost)}
              </span>
            )}
            <button
              className="tclose"
              onClick={e => { e.stopPropagation(); if (!dragKey.current) closeTab(k) }}
            >✕</button>
          </div>
        )
      })}
      <button className="tadd" title="Nova aba" onClick={newTab}>＋</button>
      <button
        className="tadd"
        title={state.screen === 'overview' ? 'Voltar ao chat' : 'Visão geral das abas'}
        onClick={() => dispatch({
          type: 'SET_SCREEN',
          screen: state.screen === 'overview' ? 'chat' : 'overview'
        })}
        style={{ fontSize: '16px', padding: '9px 12px' }}
      >
        {state.screen === 'overview' ? '💬' : '⊞'}
      </button>
      <ThemeToggle />
      </div>
      <button
        className="tab-scroll-btn"
        onClick={() => scrollTabs(1)}
        disabled={!canScrollRight}
        title="Scroll para direita"
        aria-label="Scroll para direita"
      >›</button>
    </div>
  )
}
