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
    // só conta como swipe horizontal se o movimento horizontal for dominante
    if (Math.abs(dx) < 60 || Math.abs(dx) < Math.abs(dy) * 1.5) return
    const idx = tabOrder.indexOf(activeKey)
    if (idx === -1) return
    let nextIdx
    if (dx < 0) nextIdx = idx + 1  // swipe esquerda → próxima aba
    else nextIdx = idx - 1          // swipe direita → aba anterior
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

  // indicador de abas: ponto esquerdo/direito se há abas adjacentes
  const tabIdx = tabOrder.indexOf(activeKey)
  const hasPrev = tabIdx > 0
  const hasNext = tabIdx >= 0 && tabIdx < tabOrder.length - 1

  return (
    <div
      className={'scr' + (active ? ' on' : '')}
      id="chat"
      onTouchStart={handleTouchStart}
      onTouchEnd={handleTouchEnd}
    >
      <div className="top">
        <button onClick={newTab}>＋</button>
        <div className="title">
          {hasPrev && <span style={{ opacity: 0.4, marginRight: '4px', fontSize: '12px' }}>◀</span>}
          {title}
          {hasNext && <span style={{ opacity: 0.4, marginLeft: '4px', fontSize: '12px' }}>▶</span>}
        </div>

        {editingUrl ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: '4px', flex: 1, minWidth: 0 }}>
            <input
              ref={urlInputRef}
              className="txt"
              style={{ flex: 1, fontSize: '13px', padding: '4px 8px', minWidth: 0 }}
              placeholder="http://100.x.x.x:5173"
              value={urlDraft}
              onChange={e => setUrlDraft(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') saveUrl(); if (e.key === 'Escape') setEditingUrl(false) }}
            />
            {urlDraft && (
              <button onClick={() => setUrlDraft('')} style={{ background: 'var(--gray)', padding: '4px 8px', fontSize: '13px' }} title="Limpar">✕</button>
            )}
            <button onClick={saveUrl} style={{ background: '#2e7d32', padding: '4px 10px', fontSize: '13px' }}>✓</button>
            <button onClick={() => setEditingUrl(false)} style={{ background: 'var(--gray)', padding: '4px 8px', fontSize: '13px' }}>✕</button>
          </div>
        ) : (
          <>
            {weburl && (
              <a className="web on" href={weburl} target="_blank" rel="noopener">🌐 Front</a>
            )}
            <button
              onClick={openUrlEdit}
              style={{ background: 'var(--gray)', padding: '5px 8px', fontSize: '14px' }}
              title={weburl ? 'Editar URL do front' : 'Definir URL do front'}
            >
              {weburl ? '✏️' : '📌'}
            </button>
          </>
        )}

        <button
          id="autobtn"
          className={autoOn ? 'autoon' : 'autooff'}
          onClick={toggleAuto}
        >
          {autoOn ? '🤖 Auto: ON' : '🤖 Auto: OFF'}
        </button>
        <button onClick={openUsage} style={{ background: 'var(--gray)' }} title="Ver uso / custo">💰</button>
        <button
          onClick={() => dispatch({ type: 'SET_SCREEN', screen: 'prompt_history' })}
          style={{ background: 'var(--gray)' }}
          title="Histórico de prompts"
        >📜</button>
        <button onClick={clearChat}>🧹</button>
        <button className="amber" onClick={interrupt}>■</button>
        {activeTab && (
          <button
            className="red"
            onClick={closeTab}
            title="Fechar esta aba"
            style={{ padding: '12px 12px' }}
          >✕</button>
        )}
      </div>
      <MessageLog />
      <PermissionPanel />
      <QuickPromptsBar />
      <StagedFileChip />
      <InputBar />
    </div>
  )
}
