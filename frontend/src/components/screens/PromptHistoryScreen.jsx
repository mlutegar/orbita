import React, { useState, useEffect, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import { copyToClipboard } from '../../utils/clipboard'

// ── Favoritos persistidos no localStorage ────────────────────────────────────
function usePromptFavorites() {
  const [favs, setFavs] = useState(() => {
    try { return JSON.parse(localStorage.getItem('prompt_favorites') || '[]') } catch { return [] }
  })
  const toggle = useCallback((text) => {
    setFavs(prev => {
      const exists = prev.some(f => f.text === text)
      const next = exists
        ? prev.filter(f => f.text !== text)
        : [{ text, ts: Math.floor(Date.now() / 1000) }, ...prev]
      localStorage.setItem('prompt_favorites', JSON.stringify(next))
      return next
    })
  }, [])
  const isFav = useCallback((text) => favs.some(f => f.text === text), [favs])
  return { favs, toggle, isFav }
}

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
  const [tab, setTab] = useState('history') // 'history' | 'favorites' | 'transcripts'
  const { favs, toggle, isFav } = usePromptFavorites()

  // ── Busca nas transcrições (#7) ─────────────────────────────────────────
  const [transcriptResults, setTranscriptResults] = useState([])
  const [transcriptLoading, setTranscriptLoading] = useState(false)
  const searchTranscripts = useCallback(async (q) => {
    if (!q.trim()) { setTranscriptResults([]); return }
    setTranscriptLoading(true)
    try {
      const path = activeTab?.path ? `&path=${encodeURIComponent(activeTab.path)}` : ''
      const r = await apiFetch(`/api/search_transcripts?q=${encodeURIComponent(q)}${path}`)
      const d = await r.json()
      setTranscriptResults(d.results || [])
    } catch { setTranscriptResults([]) }
    setTranscriptLoading(false)
  }, [activeTab?.path])

  // Dispara busca com debounce ao digitar na aba transcrições
  useEffect(() => {
    if (tab !== 'transcripts') return
    const t = setTimeout(() => searchTranscripts(search), 400)
    return () => clearTimeout(t)
  }, [search, tab, searchTranscripts])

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

  function reusePrompt(text) {
    dispatch({ type: 'SET_PREFILL', text })
    dispatch({ type: 'SET_SCREEN', screen: 'chat' })
  }

  async function copy(text) {
    const ok = await copyToClipboard(text)
    dispatch({ type: 'SET_FLASH', flash: { text: ok ? 'Prompt copiado ✓' : 'Falha ao copiar', kind: ok ? 'ok' : 'err' } })
  }

  async function clearAll() {
    if (!activeTab) return
    if (!confirm(`Apagar todo o histórico de prompts de "${activeTab.name}"?`)) return
    await api('/api/prompt_history/clear', { path: activeTab.path })
    load()
  }

  const term = search.trim().toLowerCase()
  const sourceItems = tab === 'favorites' ? favs : items
  const shown = sourceItems.filter(it => !term || (it.text || '').toLowerCase().includes(term))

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
          📜 {tab === 'favorites' ? 'Favoritos' : `Histórico${activeTab ? ` · ${activeTab.name}` : ''}`}
        </div>
        {tab === 'history' && <button onClick={load} style={{ background: 'var(--gray)' }}>🔄</button>}
      </div>

      {/* Abas: Histórico | Favoritos */}
      <div className="ph-tabs">
        <button
          className={'ph-tab' + (tab === 'history' ? ' ph-tab--active' : '')}
          onClick={() => setTab('history')}
        >
          📜 Histórico
        </button>
        <button
          className={'ph-tab' + (tab === 'favorites' ? ' ph-tab--active' : '')}
          onClick={() => setTab('favorites')}
        >
          ⭐ Favoritos {favs.length > 0 ? `(${favs.length})` : ''}
        </button>
        <button
          className={'ph-tab' + (tab === 'transcripts' ? ' ph-tab--active' : '')}
          onClick={() => setTab('transcripts')}
        >
          🔍 Respostas
        </button>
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
                ? `${shown.length} resultado${shown.length !== 1 ? 's' : ''} de ${sourceItems.length}`
                : `${sourceItems.length} prompt${sourceItems.length !== 1 ? 's' : ''} ${tab === 'favorites' ? 'favoritos' : 'salvos'}`}
            </span>
            {tab === 'history' && activeTab && items.length > 0 && (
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

        {/* ── Aba: Respostas do Claude (#7) ──────────────────────────── */}
        {tab === 'transcripts' && (
          <>
            {transcriptLoading && <div style={{ color: 'var(--muted)', fontSize: '14px' }}>⏳ Buscando...</div>}
            {!transcriptLoading && search.trim() && transcriptResults.length === 0 && (
              <div style={{ color: 'var(--muted)', fontSize: '14px' }}>Nenhum resultado.</div>
            )}
            {!search.trim() && (
              <div style={{ color: 'var(--muted)', fontSize: '13px' }}>Digite algo para buscar nas respostas do Claude.</div>
            )}
            {transcriptResults.map((it, i) => (
              <div key={i} style={{ background: 'var(--card)', padding: '12px 16px', borderRadius: '12px', display: 'flex', flexDirection: 'column', gap: '6px' }}>
                <div style={{ fontSize: '11px', color: 'var(--muted)' }}>
                  {it.type === 'user' ? '👤 Você' : '🤖 Claude'} · {formatTs(it.ts)} {it.project ? `· ${it.project}` : ''}
                </div>
                <div style={{ fontSize: '13px', whiteSpace: 'pre-wrap', wordBreak: 'break-word', maxHeight: '120px', overflow: 'hidden' }}>
                  {highlight(it.text)}
                </div>
                <div style={{ display: 'flex', gap: '8px' }}>
                  {activeTab && it.type === 'user' && (
                    <button onClick={() => reusePrompt(it.text)} style={{ background: 'var(--gray)', padding: '5px 10px', fontSize: '12px' }}>↩ Usar</button>
                  )}
                  <button onClick={() => copy(it.text)} style={{ background: 'var(--gray)', padding: '5px 10px', fontSize: '12px' }}>📋 Copiar</button>
                </div>
              </div>
            ))}
          </>
        )}

        {tab !== 'transcripts' && shown.map((it, i) => (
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
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              {activeTab && (
                <button
                  onClick={() => reusePrompt(it.text)}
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
              <button
                onClick={() => toggle(it.text)}
                title={isFav(it.text) ? 'Remover dos favoritos' : 'Salvar nos favoritos'}
                style={{
                  padding: '6px 10px', fontSize: '14px',
                  background: isFav(it.text) ? 'rgba(255,193,7,0.18)' : 'var(--gray)',
                  border: isFav(it.text) ? '1px solid #ffc107' : '1px solid transparent',
                  borderRadius: '8px', cursor: 'pointer',
                }}
              >
                {isFav(it.text) ? '⭐' : '☆'}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
