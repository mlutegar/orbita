import React, { useState, useEffect, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'

function formatTs(ts) {
  if (!ts) return 'Data desconhecida'
  const d = new Date(ts * 1000)
  const hoje = new Date()
  const ontem = new Date(hoje)
  ontem.setDate(ontem.getDate() - 1)

  const hora = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })

  if (d.toDateString() === hoje.toDateString()) return `Hoje às ${hora}`
  if (d.toDateString() === ontem.toDateString()) return `Ontem às ${hora}`
  return d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric' }) + ` às ${hora}`
}

function timeAgo(ts) {
  if (!ts) return ''
  const diff = Date.now() / 1000 - ts
  if (diff < 60) return 'agora mesmo'
  if (diff < 3600) return `há ${Math.floor(diff / 60)} min`
  if (diff < 86400) return `há ${Math.floor(diff / 3600)} h`
  return `há ${Math.floor(diff / 86400)} d`
}

export default function SessionHistoryScreen({ active }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const activeTab = activeKey ? tabs[activeKey] : null

  const [sessions, setSessions] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [deletingKey, setDeletingKey] = useState(null)
  const [openingKey, setOpeningKey] = useState(null)

  const load = useCallback(async () => {
    const path = activeTab?.path
    if (!path) return
    setLoading(true)
    setError(null)
    try {
      const r = await apiFetch(`/api/sessions?path=${encodeURIComponent(path)}`)
      const d = await r.json()
      if (d.error) { setError(d.error); setSessions([]) }
      else setSessions(d.sessions || [])
    } catch (e) {
      setError('Erro ao carregar: ' + e.message)
    }
    setLoading(false)
  }, [activeTab?.path])

  useEffect(() => {
    if (active) load()
  }, [active, load])

  function close() {
    dispatch({ type: 'SET_SCREEN', screen: activeKey && tabs[activeKey] ? 'chat' : 'picker' })
  }

  async function openSession(key) {
    setOpeningKey(key)
    try {
      await api('/api/sessions/open', { key })
      dispatch({ type: 'SET_SCREEN', screen: 'chat' })
    } catch (e) {
      setError('Erro ao abrir: ' + e.message)
    }
    setOpeningKey(null)
  }

  async function forkSession(key) {
    setOpeningKey(key)
    try {
      const r = await api('/api/sessions/fork', { key })
      const d = await r.json()
      if (d.error) { alert(d.error); setOpeningKey(null); return }
      dispatch({ type: 'SET_SCREEN', screen: 'chat' })
    } catch (e) {
      setError('Erro ao ramificar: ' + e.message)
    }
    setOpeningKey(null)
  }

  async function deleteSession(key) {
    const s = sessions.find(s => s.key === key)
    if (!confirm(`Apagar esta sessão?\n\n"${s?.last_msg?.slice(0, 80) || 'sessão sem mensagens'}"\n\nEsta ação não pode ser desfeita.`)) return
    setDeletingKey(key)
    try {
      const r = await api('/api/sessions/delete', { key })
      const d = await r.json()
      if (d.error) { alert(d.error); return }
      setSessions(prev => prev.filter(s => s.key !== key))
    } catch (e) {
      setError('Erro ao apagar: ' + e.message)
    }
    setDeletingKey(null)
  }

  const projectName = activeTab?.name || 'projeto'

  return (
    <div className={'scr' + (active ? ' on' : '')} id="session_history">
      <div className="top">
        <button onClick={close}>‹ Voltar</button>
        <div className="title">📚 Sessões · {projectName}</div>
        <button onClick={load} style={{ background: 'var(--gray)' }}>🔄</button>
      </div>

      <div className="pad" style={{ flex: 1, overflow: 'auto', display: 'flex', flexDirection: 'column', gap: '12px' }}>

        {/* Info */}
        <div style={{ background: 'var(--card)', padding: '14px 16px', borderRadius: '12px' }}>
          <div style={{ fontSize: '13px', color: 'var(--muted)' }}>
            {loading
              ? '⏳ Carregando...'
              : error
                ? <span style={{ color: '#ff8a80' }}>{error}</span>
                : `${sessions.length} sessão${sessions.length !== 1 ? 'ões' : ''} encontrada${sessions.length !== 1 ? 's' : ''}`}
          </div>
          {!loading && sessions.length > 0 && (
            <div style={{ fontSize: '12px', color: 'var(--muted)', marginTop: '4px' }}>
              Toque em uma sessão para reabri-la em nova aba
            </div>
          )}
        </div>

        {/* Lista */}
        {!loading && !error && sessions.length === 0 && (
          <div style={{ color: 'var(--muted)', fontSize: '14px', padding: '10px 0' }}>
            Nenhuma sessão anterior encontrada.
          </div>
        )}

        {sessions.map(s => (
          <div
            key={s.key}
            style={{
              background: 'var(--card)',
              borderRadius: '12px',
              overflow: 'hidden',
              border: s.is_open ? '1px solid var(--green)' : '1px solid var(--border)',
              opacity: deletingKey === s.key ? 0.4 : 1,
              transition: 'opacity 0.2s',
            }}
          >
            {/* Header do card */}
            <div style={{ padding: '12px 14px 8px', display: 'flex', alignItems: 'flex-start', gap: '8px' }}>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                  {s.is_open && (
                    <span style={{
                      fontSize: '10px', fontWeight: 700, padding: '2px 6px',
                      borderRadius: '6px', background: 'var(--green)', color: '#fff',
                      flexShrink: 0,
                    }}>ABERTA</span>
                  )}
                  <span style={{ fontSize: '13px', color: 'var(--fg)', fontWeight: 600 }}>
                    {formatTs(s.last_active || s.created_at)}
                  </span>
                  <span style={{ fontSize: '12px', color: 'var(--muted)' }}>
                    · {timeAgo(s.last_active || s.created_at)}
                  </span>
                </div>
                <div style={{ fontSize: '12px', color: 'var(--muted)', marginTop: '2px' }}>
                  {s.msg_count} mensagem{s.msg_count !== 1 ? 'ns' : ''}
                  {s.created_at && s.last_active && s.created_at !== s.last_active && (
                    <span> · criada {formatTs(s.created_at)}</span>
                  )}
                </div>
              </div>
            </div>

            {/* Preview da última mensagem */}
            {s.last_msg && (
              <div style={{
                margin: '0 14px 10px',
                padding: '8px 10px',
                background: 'var(--card2)',
                borderRadius: '8px',
                fontSize: '13px',
                color: s.last_type === 'user' ? 'var(--fg)' : 'var(--muted)',
                lineHeight: '1.4',
                whiteSpace: 'pre-wrap',
                wordBreak: 'break-word',
                maxHeight: '80px',
                overflow: 'hidden',
              }}>
                <span style={{ fontSize: '10px', color: 'var(--muted)', marginRight: '4px' }}>
                  {s.last_type === 'user' ? '👤' : '🤖'}
                </span>
                {s.last_msg}
              </div>
            )}

            {/* Ações */}
            <div style={{ padding: '0 14px 12px', display: 'flex', gap: '8px' }}>
              {s.is_open ? (
                <button
                  onClick={() => { dispatch({ type: 'SET_SCREEN', screen: 'chat' }) }}
                  style={{ flex: 1, background: 'var(--green)', padding: '8px', fontSize: '13px', fontWeight: 600 }}
                >
                  💬 Ir para aba aberta
                </button>
              ) : (
                <button
                  onClick={() => openSession(s.key)}
                  disabled={openingKey === s.key}
                  style={{ flex: 1, background: 'var(--purple)', padding: '8px', fontSize: '13px', fontWeight: 600 }}
                >
                  {openingKey === s.key ? '⏳ Abrindo...' : '↩ Reabrir sessão'}
                </button>
              )}
              <button
                onClick={() => forkSession(s.key)}
                disabled={openingKey === s.key}
                style={{ background: 'var(--card2)', padding: '8px 12px', fontSize: '13px' }}
                title="Ramificar (fork): abre uma nova aba herdando o contexto, sem mexer nesta"
              >
                ⑂
              </button>
              {!s.is_open && (
                <button
                  onClick={() => deleteSession(s.key)}
                  disabled={deletingKey === s.key}
                  style={{ background: 'var(--card2)', padding: '8px 12px', fontSize: '13px', color: '#f87171' }}
                  title="Apagar sessão"
                >
                  🗑
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
