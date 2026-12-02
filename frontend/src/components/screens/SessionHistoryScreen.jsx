import React, { useState, useEffect, useCallback, useMemo } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import Icon from '../Icon'

// ── Preview rápido de sessão (#8) ──────────────────────────────────────────
function SessionPreview({ sessionKey }) {
  const [msgs, setMsgs] = useState(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    apiFetch(`/api/sessions/preview?key=${encodeURIComponent(sessionKey)}`)
      .then(r => r.json())
      .then(d => { if (!cancelled) setMsgs(d.items || []) })
      .catch(() => { if (!cancelled) setMsgs([]) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [sessionKey])

  if (loading) return (
    <div style={{ padding: '6px 14px 10px', fontSize: '12px', color: 'var(--muted)' }}><Icon name="working" /> Carregando...</div>
  )
  const visible = (msgs || []).filter(m => m.type === 'user' || m.type === 'assistant').slice(0, 6)
  if (!visible.length) return (
    <div style={{ padding: '6px 14px 10px', fontSize: '12px', color: 'var(--muted)' }}>Sem mensagens.</div>
  )
  return (
    <div style={{ padding: '0 14px 10px', display: 'flex', flexDirection: 'column', gap: '5px' }}>
      {visible.map((m, i) => (
        <div key={i} style={{
          padding: '5px 9px', background: 'var(--card2)', borderRadius: '7px',
          fontSize: '12px', color: m.type === 'user' ? 'var(--fg)' : 'var(--muted)',
          lineHeight: '1.4', maxHeight: '52px', overflow: 'hidden',
        }}>
          <span style={{ fontSize: '10px', marginRight: '4px' }}>{m.type === 'user' ? <Icon name="user" /> : <Icon name="bot" />}</span>
          {(m.text || '').slice(0, 200)}
        </div>
      ))}
    </div>
  )
}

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

function getDateGroup(ts) {
  if (!ts) return 'Sem data'
  const diff = (new Date() / 1000 - ts)
  if (diff < 86400) return 'Hoje'
  if (diff < 172800) return 'Ontem'
  if (diff < 604800) return 'Esta semana'
  if (diff < 2592000) return 'Este mês'
  return 'Mais antigo'
}

export default function SessionHistoryScreen({ active }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const activeTab = activeKey ? tabs[activeKey] : null
  const allProjects = !activeTab?.path  // modo "todos os projetos"

  const [sessions, setSessions] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [deletingKey, setDeletingKey] = useState(null)
  const [openingKey, setOpeningKey] = useState(null)
  const [search, setSearch] = useState('')
  const [previewKey, setPreviewKey] = useState(null)  // chave da sessão com preview expandido

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const url = activeTab?.path
        ? `/api/sessions?path=${encodeURIComponent(activeTab.path)}`
        : `/api/sessions`
      const r = await apiFetch(url)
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

  // Atualiza badge "ABERTA" em tempo real: deriva do estado de tabs no AppContext
  const openKeys = useMemo(() => new Set(Object.keys(state.tabs)), [state.tabs])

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
    const label = prompt('Nome para a ramificação (opcional — Enter para ignorar):')
    if (label === null) return  // cancelou
    setOpeningKey(key)
    try {
      const r = await api('/api/sessions/fork', { key })
      const d = await r.json()
      if (d.error) { alert(d.error); setOpeningKey(null); return }
      if (label && label.trim() && d.key) {
        try { await api('/api/label', { key: d.key, label: label.trim() }) } catch {}
      }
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

  const lq = search.toLowerCase()
  const filteredSessions = search
    ? sessions.filter(s =>
        (s.project_name || '').toLowerCase().includes(lq) ||
        (s.first_msg || '').toLowerCase().includes(lq) ||
        (s.last_msg || '').toLowerCase().includes(lq)
      )
    : sessions

  const projectName = activeTab?.name || 'projeto'

  return (
    <div className={'scr' + (active ? ' on' : '')} id="session_history">
      <div className="top">
        <button onClick={close}>‹ Voltar</button>
        <div className="title"><Icon name="library" /> {allProjects ? 'Todas as sessões' : `Sessões · ${projectName}`}</div>
        <button onClick={load} style={{ background: 'var(--gray)' }}><Icon name="refresh" /></button>
      </div>

      <div className="pad" style={{ flex: 1, overflow: 'auto', display: 'flex', flexDirection: 'column', gap: '10px' }}>

        {/* Info */}
        <div style={{ background: 'var(--card)', padding: '12px 16px', borderRadius: '12px' }}>
          <div style={{ fontSize: '13px', color: 'var(--muted)' }}>
            {loading
              ? <><Icon name="working" />{" Carregando..."}</>
              : error
                ? <span style={{ color: '#ff8a80' }}>{error}</span>
                : `${sessions.length} sessão${sessions.length !== 1 ? 'ões' : ''} encontrada${sessions.length !== 1 ? 's' : ''}`}
          </div>
          {!loading && sessions.length > 0 && (
            <div style={{ fontSize: '12px', color: 'var(--muted)', marginTop: '2px' }}>
              Toque em uma sessão para reabri-la
            </div>
          )}
        </div>

        {/* Campo de busca */}
        {!loading && sessions.length > 0 && (
          <input
            placeholder="Buscar sessões..."
            value={search}
            onChange={e => setSearch(e.target.value)}
            style={{ width: '100%', padding: '10px 14px', borderRadius: '10px', border: '1px solid var(--border)', background: 'var(--card)', color: 'var(--fg)', fontSize: '14px', boxSizing: 'border-box' }}
          />
        )}

        {/* Lista vazia */}
        {!loading && !error && sessions.length === 0 && (
          <div style={{ color: 'var(--muted)', fontSize: '14px', padding: '10px 0' }}>
            Nenhuma sessão anterior encontrada.
          </div>
        )}

        {/* Lista com agrupamento por data */}
        {filteredSessions.reduce((acc, s, i, arr) => {
          // is_open derivado do estado de tabs em tempo real (não do snapshot da API)
          const isOpen = openKeys.has(s.key)
          const tsRef = s.last_active || s.created_at
          const g = getDateGroup(tsRef)
          const prev = i > 0 ? getDateGroup(arr[i - 1].last_active || arr[i - 1].created_at) : null
          if (g !== prev) acc.push(
            <div key={'grp-' + g} style={{
              fontSize: '11px', fontWeight: 700, color: 'var(--muted)',
              textTransform: 'uppercase', letterSpacing: '0.08em',
              padding: '4px 2px 0', marginTop: acc.length > 0 ? '8px' : 0,
            }}>{g}</div>
          )
          acc.push(
            <div
              key={s.key}
              style={{
                background: 'var(--card)',
                borderRadius: '12px',
                overflow: 'hidden',
                border: isOpen ? '1px solid var(--green)' : '1px solid var(--border)',
                opacity: deletingKey === s.key ? 0.4 : 1,
                transition: 'opacity 0.2s',
              }}
            >
              {/* Área clicável — toque principal para reabrir */}
              <div
                onClick={() => isOpen
                  ? dispatch({ type: 'SET_SCREEN', screen: 'chat' })
                  : openSession(s.key)
                }
                style={{ padding: '12px 14px 10px', cursor: 'pointer' }}
              >
                {/* Nome do projeto (só no modo "todos os projetos") */}
                {allProjects && s.project_name && (
                  <div style={{ fontSize: '12px', fontWeight: 700, color: 'var(--purple)', marginBottom: '5px', letterSpacing: '0.02em' }}>
                    <Icon name="folder" /> {s.project_name}
                  </div>
                )}

                {/* Linha: badges à esquerda, data+tempo à direita */}
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px', marginBottom: '4px' }}>
                  <div style={{ display: 'flex', gap: '5px', alignItems: 'center', flexShrink: 0 }}>
                    {isOpen && (
                      <span style={{
                        fontSize: '10px', fontWeight: 700, padding: '2px 6px',
                        borderRadius: '6px', background: 'var(--green)', color: '#fff',
                      }}>ABERTA</span>
                    )}
                    <span
                      title={s.has_claude_context ? 'Contexto do Claude salvo — retoma com memória completa' : 'Só histórico visual — Claude não vai lembrar desta conversa'}
                      style={{
                        fontSize: '10px', padding: '2px 6px', borderRadius: '6px',
                        background: s.has_claude_context ? 'rgba(139,92,246,0.2)' : 'rgba(var(--ov), 0.07)',
                        color: s.has_claude_context ? 'var(--purple)' : 'var(--muted)',
                      }}>
                      {s.has_claude_context ? <><Icon name="check" />{" contexto"}</> : <><Icon name="warn" />{" só histórico"}</>}
                    </span>
                  </div>
                  <div style={{ fontSize: '12px', color: 'var(--muted)', textAlign: 'right', whiteSpace: 'nowrap' }}>
                    {tsRef ? `${formatTs(tsRef)} · ${timeAgo(tsRef)}` : 'Sem data'}
                  </div>
                </div>

                {/* Preview da última mensagem */}
                {s.last_msg && (
                  <div style={{
                    padding: '7px 10px',
                    background: 'var(--card2)',
                    borderRadius: '8px',
                    fontSize: '13px',
                    color: s.last_type === 'user' ? 'var(--fg)' : 'var(--muted)',
                    lineHeight: '1.4',
                    maxHeight: '64px',
                    overflow: 'hidden',
                    marginBottom: '6px',
                  }}>
                    <span style={{ fontSize: '10px', color: 'var(--muted)', marginRight: '4px' }}>
                      {s.last_type === 'user' ? <Icon name="user" /> : <Icon name="bot" />}
                    </span>
                    {s.last_msg.slice(0, 160)}
                  </div>
                )}

                {/* Metadados compactos */}
                <div style={{ fontSize: '11px', color: 'var(--muted)' }}>
                  {s.msg_count} mensagem{s.msg_count !== 1 ? 'ns' : ''}
                  {s.cost_usd > 0 && <span> · ${s.cost_usd.toFixed(4)}</span>}
                </div>
              </div>

              {/* Preview rápido (#8) */}
              {previewKey === s.key && <SessionPreview sessionKey={s.key} />}

              {/* Ações */}
              <div style={{ padding: '0 10px 10px', display: 'flex', gap: '6px' }}>
                {isOpen ? (
                  <button
                    onClick={() => dispatch({ type: 'SET_SCREEN', screen: 'chat' })}
                    style={{ flex: 1, background: 'var(--green)', padding: '10px 8px', fontSize: '13px', fontWeight: 600 }}
                  >
                    <Icon name="chat" /> Ir para aba aberta
                  </button>
                ) : (
                  <button
                    onClick={() => openSession(s.key)}
                    disabled={openingKey === s.key}
                    style={{ flex: 1, background: 'var(--purple)', padding: '10px 8px', fontSize: '13px', fontWeight: 600 }}
                  >
                    {openingKey === s.key ? <><Icon name="working" />{" Abrindo..."}</> : <><Icon name="undo" />{" Reabrir"}</>}
                  </button>
                )}
                <button
                  onClick={() => forkSession(s.key)}
                  disabled={openingKey === s.key}
                  style={{ background: 'var(--card2)', padding: '10px 0', minWidth: '44px', fontSize: '15px' }}
                  title="Ramificar (fork): abre uma nova aba herdando o contexto, sem mexer nesta"
                >
                  ⑂
                </button>
                <button
                  onClick={() => setPreviewKey(previewKey === s.key ? null : s.key)}
                  style={{ background: previewKey === s.key ? 'var(--blue)' : 'var(--card2)', padding: '10px 0', minWidth: '44px', fontSize: '15px' }}
                  title="Ver preview das mensagens"
                >
                  <Icon name="eye" />
                </button>
                <button
                  onClick={() => window.open('/api/sessions/export?key=' + encodeURIComponent(s.key), '_blank')}
                  style={{ background: 'var(--card2)', padding: '10px 0', minWidth: '44px', fontSize: '15px' }}
                  title="Exportar transcrição como Markdown"
                >
                  <Icon name="download" />
                </button>
                {!isOpen && (
                  <button
                    onClick={() => deleteSession(s.key)}
                    disabled={deletingKey === s.key}
                    style={{ background: 'var(--card2)', padding: '10px 0', minWidth: '44px', fontSize: '15px', color: 'var(--t-red)' }}
                    title="Apagar sessão"
                  >
                    <Icon name="trash" />
                  </button>
                )}
              </div>
            </div>
          )
          return acc
        }, [])}
      </div>
    </div>
  )
}
