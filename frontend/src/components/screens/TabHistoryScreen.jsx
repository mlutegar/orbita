import React, { useState, useEffect, useCallback, useMemo } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import useClosedTabs, { timeAgoShort } from '../../hooks/useClosedTabs'
import Icon from '../Icon'

const BTN = { minHeight: 44, minWidth: 44, padding: '10px 12px', fontSize: 14, fontWeight: 600, borderRadius: 10 }
const FIELD = {
  minHeight: 44, padding: '10px 12px', borderRadius: 10, border: '1px solid var(--border)',
  background: 'var(--card)', color: 'var(--fg)', fontSize: 14, boxSizing: 'border-box',
}

function fmtDate(ts) {
  if (!ts) return ''
  return new Date(ts * 1000).toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

function snippet(text, q) {
  const i = text.toLowerCase().indexOf(q)
  if (i < 0) return text.slice(0, 140)
  const a = Math.max(0, i - 50)
  return (a > 0 ? '…' : '') + text.slice(a, i + q.length + 90) + '…'
}

/**
 * "Histórico de abas" (P08): abas fechadas (recuperáveis) + sessões do CLI em
 * ~/.claude/projects que ainda não estão no Órbita. Busca por nome, pasta, grupo
 * e CONTEÚDO da conversa (reaproveita /api/search_transcripts).
 */
export default function TabHistoryScreen({ active }) {
  const { state, dispatch } = useApp()
  const { tabGroups = {} } = state
  const { closedTabs: liveClosed, reopen, deletePermanently } = useClosedTabs()

  const [mode, setMode] = useState('closed')            // 'closed' | 'external'
  const [closed, setClosed] = useState([])
  const [external, setExternal] = useState([])
  const [loading, setLoading] = useState(false)
  const [extLoading, setExtLoading] = useState(false)
  const [error, setError] = useState(null)
  const [search, setSearch] = useState('')
  const [project, setProject] = useState('')
  const [group, setGroup] = useState('')                // '' todos | '__none__' | group_id
  const [hits, setHits] = useState({})                  // key -> trecho encontrado no conteúdo
  const [busyKey, setBusyKey] = useState(null)

  const loadClosed = useCallback(async () => {
    setLoading(true); setError(null)
    try {
      const r = await apiFetch('/api/closed')
      const d = await r.json()
      setClosed(d.items || [])
    } catch (e) { setError('Erro ao carregar: ' + e.message) }
    setLoading(false)
  }, [])

  const loadExternal = useCallback(async () => {
    setExtLoading(true)
    try {
      const r = await apiFetch('/api/closed/external', { timeout: 30000 })
      const d = await r.json()
      setExternal(d.items || [])
    } catch (e) { setError('Erro ao listar sessões do Claude: ' + e.message) }
    setExtLoading(false)
  }, [])

  useEffect(() => { if (active) loadClosed() }, [active, loadClosed, liveClosed])
  useEffect(() => { if (active && mode === 'external') loadExternal() }, [active, mode, loadExternal])

  // Busca por conteúdo: reaproveita /api/search_transcripts (debounce 300ms)
  const q = search.trim().toLowerCase()
  useEffect(() => {
    if (!active || q.length < 2) { setHits({}); return }
    let cancelled = false
    const id = setTimeout(async () => {
      try {
        const r = await apiFetch(`/api/search_transcripts?q=${encodeURIComponent(q)}&limit=500`)
        const d = await r.json()
        if (cancelled) return
        const m = {}
        for (const it of d.results || []) if (!m[it.key]) m[it.key] = it.text
        setHits(m)
      } catch { if (!cancelled) setHits({}) }
    }, 300)
    return () => { cancelled = true; clearTimeout(id) }
  }, [q, active])

  const projects = useMemo(() => {
    const src = mode === 'closed' ? closed : external
    const m = new Map()
    for (const c of src) if (c.path && !m.has(c.path)) m.set(c.path, c.project_name)
    return [...m.entries()].sort((a, b) => a[1].localeCompare(b[1]))
  }, [closed, external, mode])

  const groupOptions = useMemo(() => {
    const m = new Map()
    for (const [id, g] of Object.entries(tabGroups)) m.set(id, g.name)
    for (const c of closed) if (c.group_exists && c.group_id && !m.has(c.group_id)) m.set(c.group_id, c.group_name)
    return [...m.entries()]
  }, [tabGroups, closed])

  const closedFiltered = closed.filter(c => {
    if (project && c.path !== project) return false
    const gid = c.group_exists ? c.group_id : null
    if (group === '__none__' && gid) return false
    if (group && group !== '__none__' && gid !== group) return false
    if (!q) return true
    return [c.name, c.path, c.project_name, c.group_name, c.last_msg].some(v => (v || '').toLowerCase().includes(q))
      || !!hits[c.key]
  })

  const externalFiltered = external.filter(e => {
    if (project && e.path !== project) return false
    if (!q) return true
    return [e.name, e.path, e.project_name, e.first_msg].some(v => (v || '').toLowerCase().includes(q))
  })

  function close() {
    dispatch({ type: 'SET_SCREEN', screen: state.activeKey && state.tabs[state.activeKey] ? 'chat' : 'picker' })
  }

  async function onReopen(c) {
    setBusyKey(c.key)
    const r = await reopen(c.key)
    setBusyKey(null)
    if (r.ok) setClosed(prev => prev.filter(x => x.key !== c.key))
  }

  async function onDelete(c) {
    setBusyKey(c.key)
    const ok = await deletePermanently(c.key, c.name)
    setBusyKey(null)
    if (ok) setClosed(prev => prev.filter(x => x.key !== c.key))
  }

  async function onImport(e) {
    setBusyKey(e.session_id)
    dispatch({ type: 'SET_OPENING_NEW', value: true })
    try {
      const r = await api('/api/closed/import', { session_id: e.session_id }, { timeout: 60000, noRetry: true })
      const d = await r.json().catch(() => ({}))
      if (!r.ok || d.error) {
        dispatch({ type: 'SET_OPENING_NEW', value: false })
        dispatch({ type: 'SET_FLASH', flash: { text: `${d.error || 'Não foi possível importar'}`, kind: 'err', duration: 6000 } })
      } else {
        setExternal(prev => prev.filter(x => x.session_id !== e.session_id))
        dispatch({ type: 'SET_SCREEN', screen: 'chat' })
        dispatch({ type: 'SET_FLASH', flash: { text: `Sessão importada (${d.imported_messages} mensagens)`, kind: 'ok', duration: 3500 } })
      }
    } catch {
      dispatch({ type: 'SET_OPENING_NEW', value: false })
      dispatch({ type: 'SET_FLASH', flash: { text: 'Erro de conexão ao importar', kind: 'err', duration: 5000 } })
    }
    setBusyKey(null)
  }

  const list = mode === 'closed' ? closedFiltered : externalFiltered
  const isLoading = mode === 'closed' ? loading : extLoading

  return (
    <div className={'scr' + (active ? ' on' : '')} id="tab_history">
      <div className="top">
        <button onClick={close} style={{ minHeight: 44 }}>‹ Voltar</button>
        <div className="title"><Icon name="layers" /> Histórico de abas</div>
        <button onClick={() => (mode === 'closed' ? loadClosed() : loadExternal())} style={{ background: 'var(--gray)', minHeight: 44, minWidth: 44 }}><Icon name="refresh" /></button>
      </div>

      <div className="pad" style={{ flex: 1, overflow: 'auto', display: 'flex', flexDirection: 'column', gap: 10 }}>
        {/* Modo */}
        <div style={{ display: 'flex', gap: 6 }}>
          {[['closed', `Fechadas (${closed.length})`], ['external', 'Importar do Claude']].map(([id, label]) => (
            <button key={id} onClick={() => { setMode(id); setProject(''); setGroup('') }}
              style={{ ...BTN, flex: 1, background: mode === id ? 'var(--purple)' : 'var(--card2)' }}>{label}</button>
          ))}
        </div>

        {mode === 'external' && (
          <div style={{ background: 'var(--card)', padding: '10px 14px', borderRadius: 12, fontSize: 13, color: 'var(--muted)' }}>
            Sessões encontradas em <code>~/.claude/projects</code> que ainda não estão no Órbita — use para recuperar
            abas fechadas antes desta atualização. Importar abre a sessão e retoma a conversa.
          </div>
        )}

        {/* Busca + filtros */}
        <input
          placeholder="Buscar por nome, pasta ou conteúdo da conversa…"
          value={search} onChange={e => setSearch(e.target.value)}
          style={{ ...FIELD, width: '100%' }}
        />
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <select value={project} onChange={e => setProject(e.target.value)} style={{ ...FIELD, flex: '1 1 160px', minWidth: 0 }} aria-label="Filtrar por projeto">
            <option value="">Todos os projetos</option>
            {projects.map(([path, name]) => <option key={path} value={path}>{name}</option>)}
          </select>
          {mode === 'closed' && (
            <select value={group} onChange={e => setGroup(e.target.value)} style={{ ...FIELD, flex: '1 1 160px', minWidth: 0 }} aria-label="Filtrar por grupo">
              <option value="">Todos os grupos</option>
              <option value="__none__">Sem grupo</option>
              {groupOptions.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select>
          )}
        </div>

        <div style={{ fontSize: 12, color: 'var(--muted)' }}>
          {error ? <span style={{ color: '#ff8a80' }}>{error}</span>
            : isLoading ? <><Icon name="working" />{" Carregando…"}</>
            : `${list.length} resultado${list.length !== 1 ? 's' : ''}`}
        </div>

        {!isLoading && !error && list.length === 0 && (
          <div style={{ color: 'var(--muted)', fontSize: 14, padding: '10px 0' }}>
            {mode === 'closed' ? 'Nenhuma aba fechada encontrada.' : 'Nenhuma sessão externa encontrada.'}
          </div>
        )}

        {mode === 'closed' && closedFiltered.map(c => (
          <div key={c.key} style={{ background: 'var(--card)', borderRadius: 12, border: '1px solid var(--border)', padding: '12px 14px', opacity: busyKey === c.key ? 0.5 : 1 }}>
            <div style={{ fontSize: 15, fontWeight: 700, wordBreak: 'break-word' }}>{c.name}</div>
            <div style={{ fontSize: 12, color: 'var(--purple)', marginTop: 2, wordBreak: 'break-all' }}><Icon name="folder" /> {c.path}</div>
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', margin: '6px 0', fontSize: 11, color: 'var(--muted)' }}>
              <span>fechada {timeAgoShort(c.closed_at)} · {fmtDate(c.closed_at)}</span>
              <span>· {c.msg_count} msg</span>
              {c.model && <span>· {c.model}</span>}
              <span style={{ color: c.group_exists ? 'var(--fg)' : 'var(--muted)' }}>
                · {c.group_exists ? `grupo: ${c.group_name}` : c.group_name ? `grupo "${c.group_name}" não existe mais → Sem grupo` : 'Sem grupo'}
              </span>
              {!c.has_context && <span>· <Icon name="warn" size="sm" /> só histórico (sem contexto do Claude)</span>}
              {c.path_exists === false && <span style={{ color: 'var(--t-red)' }}>· <Icon name="warn" size="sm" /> pasta não existe mais</span>}
            </div>
            {(hits[c.key] || c.last_msg) && (
              <div style={{ padding: '7px 10px', background: 'var(--card2)', borderRadius: 8, fontSize: 13, color: 'var(--muted)', lineHeight: 1.4, marginBottom: 8 }}>
                {hits[c.key] ? <><b><Icon name="chat" /> </b>{snippet(hits[c.key], q)}</> : <><Icon name="user" /> {c.last_msg}</>}
              </div>
            )}
            <div style={{ display: 'flex', gap: 8 }}>
              <button onClick={() => onReopen(c)} disabled={busyKey === c.key || c.path_exists === false}
                style={{ ...BTN, flex: 1, background: 'var(--purple)' }}><Icon name="undo" /> Reabrir</button>
              <button onClick={() => onDelete(c)} disabled={busyKey === c.key} title="Excluir definitivamente"
                style={{ ...BTN, background: 'var(--card2)', color: 'var(--t-red)' }}><Icon name="trash" /> Excluir</button>
            </div>
          </div>
        ))}

        {mode === 'external' && externalFiltered.map(e => (
          <div key={e.session_id} style={{ background: 'var(--card)', borderRadius: 12, border: '1px solid var(--border)', padding: '12px 14px', opacity: busyKey === e.session_id ? 0.5 : 1 }}>
            <div style={{ fontSize: 15, fontWeight: 700, wordBreak: 'break-word' }}>{e.name}</div>
            <div style={{ fontSize: 12, color: 'var(--purple)', marginTop: 2, wordBreak: 'break-all' }}><Icon name="folder" /> {e.path}</div>
            <div style={{ fontSize: 11, color: 'var(--muted)', margin: '6px 0' }}>
              última atividade {timeAgoShort(e.last_active)} · {fmtDate(e.last_active)}
              {e.path_exists === false && <span style={{ color: 'var(--t-red)' }}> · <Icon name="warn" size="sm" /> pasta não existe mais</span>}
            </div>
            <div style={{ padding: '7px 10px', background: 'var(--card2)', borderRadius: 8, fontSize: 13, color: 'var(--muted)', lineHeight: 1.4, marginBottom: 8, maxHeight: 64, overflow: 'hidden' }}>
              <Icon name="user" /> {e.first_msg}
            </div>
            <button onClick={() => onImport(e)} disabled={busyKey === e.session_id || e.path_exists === false}
              style={{ ...BTN, width: '100%', background: 'var(--purple)' }}>
              {busyKey === e.session_id ? <><Icon name="working" />{" Importando…"}</> : <><Icon name="download" />{" Importar e abrir"}</>}
            </button>
          </div>
        ))}
      </div>
    </div>
  )
}
