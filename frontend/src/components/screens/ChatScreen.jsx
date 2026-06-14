import React, { useEffect } from 'react'
import { useApp } from '../../context/AppContext'
import { api, T } from '../../api'
import MessageLog from '../chat/MessageLog'
import PermissionPanel from '../chat/PermissionPanel'
import QuickPromptsBar from '../chat/QuickPromptsBar'
import StagedFileChip from '../chat/StagedFileChip'
import InputBar from '../chat/InputBar'

export default function ChatScreen({ active }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs, autoOn, stagedFile } = state

  const activeTab = activeKey ? tabs[activeKey] : null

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
    // clear perm
    const updated = { ...activeTab, permId: null, busy: false }
    dispatch({ type: 'UPSERT_TAB', tab: { ...updated, items: [{ type: 'sys', text: '🧹 limpando...' }] } })
    api('/api/clear', { path: activeTab.path }).catch(() => {})
  }

  function interrupt() {
    if (!activeTab) return
    // clear perm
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

  return (
    <div className={'scr' + (active ? ' on' : '')} id="chat">
      <div className="top">
        <button onClick={newTab}>＋ Aba</button>
        <div className="title">{title}</div>
        {weburl && (
          <a className="web on" href={weburl} target="_blank" rel="noopener">🌐 Abrir site</a>
        )}
        <button
          id="autobtn"
          className={autoOn ? 'autoon' : 'autooff'}
          onClick={toggleAuto}
        >
          {autoOn ? '🤖 Auto: ON' : '🤖 Auto: OFF'}
        </button>
        <button onClick={openUsage} style={{ background: 'var(--gray)' }} title="Ver uso / custo">💰</button>
        <button onClick={clearChat}>🧹 Limpar</button>
        <button className="amber" onClick={interrupt}>■ Parar</button>
      </div>
      <MessageLog />
      <PermissionPanel />
      <QuickPromptsBar />
      <StagedFileChip />
      <InputBar />
    </div>
  )
}
