import React, { useState, useEffect, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'

function formatTs(ts) {
  if (!ts) return ''
  const d = new Date(ts * 1000)
  return d.toLocaleString()
}

export default function PromptHistoryScreen({ active }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const activeTab = activeKey ? tabs[activeKey] : null

  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [search, setSearch] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const path = activeTab?.path || ''
      const url = path ? `/api/prompt_history?path=${encodeURIComponent(path)}` : '/api/prompt_history'
      const r = await apiFetch(url)
      const d = await r.json()
      if (d.error) {
        setError(d.error)
        setItems([])
      } else {
        setItems(d.items || [])
      }
    } catch (e) {
      setError('Erro ao consultar: ' + e)
    }
    setLoading(false)
  }, [activeTab])

  useEffect(() => {
    if (active) load()
  }, [active, load])

  function close() {
    if (activeKey && tabs[activeKey]) {
      dispatch({ type: 'SET_SCREEN', screen: 'chat' })
    } else {
      dispatch({ type: 'SET_SCREEN', screen: 'picker' })
    }
  }

  function useAgain(text) {
    dispatch({ type: 'SET_PREFILL', text })
    dispatch({ type: 'SET_SCREEN', screen: 'chat' })
  }

  async function copy(text) {
    try {
      await navigator.clipboard.writeText(text)
    } catch (e) {
      // silencioso
    }
  }

  async function clearAll() {
    if (!activeTab) return
    if (!confirm(`Apagar todo o histórico de prompts de "${activeTab.name}"?`)) return
    await api('/api/prompt_history/clear', { path: activeTab.path })
    load()
  }

  const term = search.trim().toLowerCase()
  const shown = items.filter(it => !term || (it.text || '').toLowerCase().includes(term))

  // Destaca o termo buscado no texto
  function highlight(text) {
    if (!term || !text) return text
    const parts = text.split(new RegExp(`(${term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi'))
    return parts.map((p, i) =>
      p.toLowerCase() === term
        ? <mark key={i} style={{ background: '#ffd166', color: '#000', borderRadius: '3px', padding: '0 2px' }}>{p}</mark>
        : p
    )
  }

  return (
    <div className={'scr' + (active ? ' on' : '')} id="prompt_history">
      <div className="top">
        <button onClick={close}>‹ Voltar</button>
        <div className="title">
          📜 Histórico {activeTab ? `· ${activeTab.name}` : '(todos os projetos)'}
        </div>
        <button onClick={load} style={{ background: 'var(--gray)' }}>🔄</button>
      </div>
      <div className="pad" style={{ flex: 1, overflow: 'auto', display: 'flex', flexDirection: 'column', gap: '12px' }}>

        <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
          <input
            className="txt"
            placeholder="🔎 filtrar prompts..."
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
            <span style={{ fontSize: '13px', color: 'var(--muted)' }}>
              {term
                ? `${shown.length} resultado${shown.length !== 1 ? 's' : ''} de ${items.length}`
                : `${items.length} prompt${items.length !== 1 ? 's' : ''} salvos`}
            </span>
            {activeTab && items.length > 0 && (
              <button className="red" onClick={clearAll} style={{ padding: '6px 12px', fontSize: '13px' }}>
                🗑 Limpar histórico
              </button>
            )}
          </div>
        </div>

        {loading && (
          <div style={{ color: 'var(--muted)', fontSize: '14px', padding: '10px 0' }}>
            ⏳ Carregando...
          </div>
        )}

        {error && (
          <div style={{ color: '#ff8a80', fontSize: '14px', padding: '8px 0' }}>
            {error}
          </div>
        )}

        {!loading && !error && shown.length === 0 && (
          <div style={{ color: 'var(--muted)', fontSize: '14px', padding: '10px 0' }}>
            Nenhum prompt salvo ainda.
          </div>
        )}

        {shown.map((it, i) => (
          <div
            key={i}
            style={{
              background: 'var(--card)', padding: '12px 16px', borderRadius: '12px',
              display: 'flex', flexDirection: 'column', gap: '8px',
            }}
          >
            <div style={{ fontSize: '12px', color: 'var(--muted)' }}>
              {formatTs(it.ts)}
              {!activeTab && it.project ? ` · ${it.project}` : ''}
            </div>
            <div style={{ fontSize: '14px', whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>
              {highlight(it.text)}
            </div>
            <div style={{ display: 'flex', gap: '8px' }}>
              {activeTab && (
                <button
                  onClick={() => useAgain(it.text)}
                  style={{ background: 'var(--gray)', padding: '6px 12px', fontSize: '13px' }}
                >
                  ↩ Usar de novo
                </button>
              )}
              <button
                onClick={() => copy(it.text)}
                style={{ background: 'var(--gray)', padding: '6px 12px', fontSize: '13px' }}
              >
                📋 Copiar
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
