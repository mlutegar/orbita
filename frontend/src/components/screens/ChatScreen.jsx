import React, { useEffect, useState, useRef, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { api, T } from '../../api'
import MessageLog from '../chat/MessageLog'
import PermissionPanel from '../chat/PermissionPanel'
import QuickPromptsBar from '../chat/QuickPromptsBar'
import StagedFileChip from '../chat/StagedFileChip'
import InputBar from '../chat/InputBar'

export default function ChatScreen({ active }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs, tabOrder, autoOn } = state
  const [editingUrl, setEditingUrl] = useState(false)
  const [urlDraft, setUrlDraft] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  const urlInputRef = useRef(null)
  const swipeStartX = useRef(null)
  const swipeStartY = useRef(null)

  const activeTab = activeKey ? tabs[activeKey] : null

  // ── Swipe horizontal para trocar de aba ─────────────────────────────────
  const handleTouchStart = useCallback(e => {
    swipeStartX.current = e.touches[0].clientX
    swipeStartY.current = e.touches[0].clientY
  }, [])

  const handleTouchEnd = useCallback(e => {
    if (swipeStartX.current === null) return
    const dx = e.changedTouches[0].clientX - swipeStartX.current
    const dy = e.changedTouches[0].clientY - swipeStartY.current
    swipeStartX.current = null
    swipeStartY.current = null
    if (Math.abs(dx) < 60 || Math.abs(dx) < Math.abs(dy) * 1.5) return
    const idx = tabOrder.indexOf(activeKey)
    if (idx === -1) return
    let nextIdx
    if (dx < 0) nextIdx = idx + 1
    else nextIdx = idx - 1
    if (nextIdx < 0 || nextIdx >= tabOrder.length) return
    dispatch({ type: 'SWITCH_TAB', key: tabOrder[nextIdx] })
  }, [activeKey, tabOrder, dispatch])

  // ── Fechar aba ──────────────────────────────────────────────────────────
  function closeTab() {
    if (!activeTab) return
    if (activeTab.busy && !confirm('O Claude ainda está trabalhando. Fechar mesmo assim?')) return
    api('/api/close', { path: activeTab.path }).catch(() => {})
  }

  function newTab() {
    dispatch({ type: 'SET_OPENING_NEW', value: true })
    dispatch({ type: 'SET_SCREEN', screen: 'picker' })
  }

  function openUsage() {
    if (window.__openUsage) window.__openUsage()
  }

  function toggleAuto() {
    const v = !autoOn
    dispatch({ type: 'SET_AUTO', on: v })
    api('/api/auto', { on: v })
  }

  function clearChat() {
    if (!activeTab) return
    if (!confirm('Limpar a conversa desta aba? O Claude vai esquecer o histórico deste projeto.')) return
    const updated = { ...activeTab, permId: null, busy: false }
    dispatch({ type: 'UPSERT_TAB', tab: { ...updated, items: [{ type: 'sys', text: '🧹 limpando...' }] } })
    api('/api/clear', { path: activeTab.path }).catch(() => {})
  }

  function interrupt() {
    if (!activeTab) return
    if (activeTab.permId) {
      dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, permId: null } })
    }
    const it = { type: 'sys', text: '⏹ parando...' }
    dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, items: [...(activeTab.items || []), it] } })
    api('/api/interrupt', { path: activeTab.path }).catch(() => {})
  }

  // Ctrl+V paste image
  useEffect(() => {
    async function handlePaste(e) {
      if (!activeTab) return
      const items = e.clipboardData?.items
      if (!items) return
      for (const item of items) {
        if (item.type.startsWith('image/')) {
          e.preventDefault()
          const blob = item.getAsFile()
          if (!blob) continue
          try {
            const fd = new FormData()
            fd.append('file', blob, 'colado.png')
            const r = await fetch('/api/paste?t=' + encodeURIComponent(T), { method: 'POST', body: fd })
            const j = await r.json()
            if (j.ok) {
              dispatch({ type: 'SET_STAGED_FILE', file: { name: j.name, path: j.path } })
            } else {
              const it = { type: 'error', text: 'Erro ao colar imagem: ' + (j.error || '') }
              dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, items: [...(activeTab.items || []), it] } })
            }
          } catch (err) {
            const it = { type: 'error', text: 'Erro ao colar: ' + err }
            dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, items: [...(activeTab.items || []), it] } })
          }
          break
        }
      }
    }
    document.addEventListener('paste', handlePaste)
    return () => document.removeEventListener('paste', handlePaste)
  }, [activeTab, dispatch])

  const weburl = activeTab?.weburl || null
  const title = activeTab?.name || 'Claude'

  function openUrlEdit() {
    setUrlDraft(weburl || '')
    setEditingUrl(true)
    setTimeout(() => urlInputRef.current?.focus(), 50)
  }

  async function saveUrl() {
    const url = urlDraft.trim()
    if (!activeTab) return
    setEditingUrl(false)
    dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, weburl: url || null } })
    await api('/api/weburl', { path: activeTab.path, url })
  }

  const tabIdx = tabOrder.indexOf(activeKey)
  const hasPrev = tabIdx > 0
  const hasNext = tabIdx >= 0 && tabIdx < tabOrder.length - 1

  function closeMenu() { setMenuOpen(false) }

  return (
    <div
      className={'scr' + (active ? ' on' : '')}
      id="chat"
      onTouchStart={handleTouchStart}
      onTouchEnd={handleTouchEnd}
    >
      {/* ── Top bar ───────────────────────────────────────────────────── */}
      <div className="top">
        {editingUrl ? (
          <div className="url-edit-row">
            <input
              ref={urlInputRef}
              className="txt"
              placeholder="http://100.x.x.x:5173"
              value={urlDraft}
              onChange={e => setUrlDraft(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') saveUrl(); if (e.key === 'Escape') setEditingUrl(false) }}
            />
            <button onClick={saveUrl} style={{ background: 'var(--green)' }}>✓</button>
            <button onClick={() => setEditingUrl(false)} style={{ background: 'var(--gray)' }}>✕</button>
          </div>
        ) : (
          <>
            <div className="title">
              {hasPrev && <span className="swipe-hint">◀</span>}
              {title}
              {hasNext && <span className="swipe-hint">▶</span>}
            </div>

            {/* Link rápido para o front, quando definido */}
            {weburl && (
              <a className="web-chip" href={weburl} target="_blank" rel="noopener">
                🌐
              </a>
            )}

            {/* Auto toggle — permanece visível pois é frequente */}
            <button
              className={'icon-btn ' + (autoOn ? 'autoon' : 'autooff')}
              onClick={toggleAuto}
              title={autoOn ? 'Auto-aprovar: ON' : 'Auto-aprovar: OFF'}
              style={{ fontSize: '14px', fontWeight: 700, width: 'auto', padding: '0 10px' }}
            >
              {autoOn ? '🤖 ON' : '🤖'}
            </button>

            {/* Botão de parar — visível apenas quando ocupado */}
            {activeTab?.busy && (
              <button
                className="icon-btn amber-btn"
                onClick={interrupt}
                title="Interromper"
                style={{ fontSize: '16px' }}
              >■</button>
            )}

            {/* Menu overflow ⋮ */}
            <button
              className="icon-btn"
              onClick={() => setMenuOpen(true)}
              title="Mais opções"
              style={{ fontWeight: 700, fontSize: '20px', letterSpacing: '-.5px' }}
            >⋮</button>
          </>
        )}
      </div>

      {/* ── Bottom-sheet de opções ─────────────────────────────────────── */}
      {menuOpen && (
        <div className="menu-overlay" onClick={closeMenu}>
          <div className="menu-sheet" onClick={e => e.stopPropagation()}>
            <div className="menu-handle" />

            {weburl ? (
              <a className="menu-item" href={weburl} target="_blank" rel="noopener">
                🌐 Abrir front-end
              </a>
            ) : null}
            <button className="menu-item" onClick={() => { closeMenu(); openUrlEdit() }}>
              {weburl ? '✏️ Editar URL do front' : '📌 Definir URL do front'}
            </button>

            <div className="menu-section-title">Aba</div>
            <button className="menu-item" onClick={() => { closeMenu(); newTab() }}>
              ＋ Nova aba
            </button>
            <button
              className="menu-item"
              onClick={() => { closeMenu(); dispatch({ type: 'SET_SCREEN', screen: 'prompt_history' }) }}
            >
              📜 Histórico de prompts
            </button>
            <button className="menu-item" onClick={() => { closeMenu(); openUsage() }}>
              💰 Ver uso / custo
            </button>

            <div className="menu-section-title">Ações</div>
            <button className="menu-item menu-item--warn" onClick={() => { closeMenu(); interrupt() }}>
              ■ Interromper Claude
            </button>
            <button className="menu-item" onClick={() => { closeMenu(); clearChat() }}>
              🧹 Limpar conversa
            </button>
            {activeTab && (
              <button className="menu-item menu-item--danger" onClick={() => { closeMenu(); closeTab() }}>
                ✕ Fechar esta aba
              </button>
            )}
          </div>
        </div>
      )}

      <MessageLog />
      <PermissionPanel />
      <QuickPromptsBar />
      <StagedFileChip />
      <InputBar />
    </div>
  )
}
