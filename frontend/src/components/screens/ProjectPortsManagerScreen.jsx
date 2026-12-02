import React, { useState, useEffect, useCallback, useRef } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import Icon from '../Icon'

/** Extrai o basename de um path (win ou unix). */
function pathBasename(p) {
  return p ? p.replace(/[/\\]+$/, '').split(/[/\\]/).pop() || p : p
}

/**
 * Tela de gerenciamento de portas por projeto.
 * Mostra todos os projetos conhecidos, suas portas configuradas,
 * permite editar e destaca conflitos (mesma porta em projetos diferentes).
 */

function PortOpenModal({ port, tsIp, lanIp, onClose }) {
  const ref = useRef(null)
  useEffect(() => {
    function onDown(e) {
      if (ref.current && !ref.current.contains(e.target)) onClose()
    }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('touchstart', onDown)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('touchstart', onDown)
    }
  }, [onClose])
  useEffect(() => {
    function onKey(e) { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const mobileIp = tsIp || lanIp
  function open(url) { window.open(url, '_blank', 'noopener,noreferrer'); onClose() }

  return (
    <div className="port-modal-overlay">
      <div className="port-modal" ref={ref}>
        <div className="port-modal-title"><Icon name="plug" /> Abrir :{port}</div>
        <button className="port-modal-btn" onClick={() => open(`http://localhost:${port}`)}>
          <span className="port-modal-icon"><Icon name="laptop" /></span>
          <span>
            <div className="port-modal-label">Computador</div>
            <div className="port-modal-sub">localhost:{port}</div>
          </span>
        </button>
        <button
          className="port-modal-btn"
          disabled={!mobileIp}
          title={!mobileIp ? 'Tailscale / LAN não detectado' : ''}
          onClick={() => mobileIp && open(`http://${mobileIp}:${port}`)}
        >
          <span className="port-modal-icon"><Icon name="phone" /></span>
          <span>
            <div className="port-modal-label">Mobile {tsIp ? '(Tailscale)' : lanIp ? '(LAN)' : ''}</div>
            <div className="port-modal-sub">{mobileIp ? `${mobileIp}:${port}` : 'Tailscale não detectado'}</div>
          </span>
        </button>
        <button className="port-modal-close" onClick={onClose}><Icon name="x" /> Fechar</button>
      </div>
    </div>
  )
}

function PortChip({ port, conflictPorts, tsIp, lanIp }) {
  const [modal, setModal] = useState(false)
  const isConflict = conflictPorts.has(port)
  return (
    <>
      <button
        className={'ppm-chip' + (isConflict ? ' ppm-chip--conflict' : '')}
        title={isConflict ? `Conflito: outra porta :${port} em outro projeto` : `Abrir :${port}`}
        onClick={() => setModal(true)}
      >
        :{port}
        {isConflict && <span className="ppm-chip-warn"><Icon name="warn" /></span>}
      </button>
      {modal && (
        <PortOpenModal port={port} tsIp={tsIp} lanIp={lanIp} onClose={() => setModal(false)} />
      )}
    </>
  )
}

function ProjectRow({ proj, conflictPorts, tsIp, lanIp, onSaved }) {
  const [editing, setEditing] = useState(false)
  const [inputVal, setInputVal] = useState('')
  const [saving, setSaving] = useState(false)
  const inputRef = useRef(null)

  useEffect(() => {
    if (editing && inputRef.current) inputRef.current.focus()
  }, [editing])

  function startEdit() {
    setInputVal(proj.ports.join(', '))
    setEditing(true)
  }

  async function save() {
    const raw = inputVal.trim()
    const parsed = raw === ''
      ? []
      : raw.split(/[\s,;]+/).map(s => parseInt(s, 10)).filter(n => !isNaN(n) && n > 0 && n < 65536)

    setSaving(true)
    try {
      await api('/api/ports/project', { key: proj.key, ports: [...new Set(parsed)] })
      onSaved()
    } catch (e) {
      console.error('Erro ao salvar:', e)
    } finally {
      setSaving(false)
      setEditing(false)
    }
  }

  function onKeyDown(e) {
    if (e.key === 'Enter') save()
    if (e.key === 'Escape') setEditing(false)
  }

  const hasConflict = proj.ports.some(p => conflictPorts.has(p))

  return (
    <div className={'ppm-row' + (hasConflict ? ' ppm-row--conflict' : '') + (proj.is_open ? ' ppm-row--open' : '')}>
      <div className="ppm-row-info">
        <div className="ppm-row-name">
          {proj.is_open && <span className="ppm-dot-open" title="Projeto aberto" />}
          {proj.name}
          {proj.is_manual && <span className="ppm-badge-manual">manual</span>}
          {proj.session_count > 1 && (
            <span className="ppm-badge-sessions" title={`${proj.session_count} abas abertas`}>
              {proj.session_count} abas
            </span>
          )}
        </div>
        <div className="ppm-row-key">{proj.key}</div>
      </div>

      <div className="ppm-row-ports">
        {editing ? (
          <div className="ppm-edit-row">
            <input
              ref={inputRef}
              className="ppm-input"
              placeholder="3000, 8080, ..."
              value={inputVal}
              onChange={e => setInputVal(e.target.value)}
              onKeyDown={onKeyDown}
              disabled={saving}
            />
            <button className="ppm-btn-save" onClick={save} disabled={saving}>{saving ? '…' : <Icon name="check" />}</button>
            <button className="ppm-btn-cancel" onClick={() => setEditing(false)} disabled={saving}><Icon name="x" /></button>
          </div>
        ) : (
          <div className="ppm-chips-row">
            {proj.ports.length === 0
              ? <span className="ppm-no-ports">sem porta</span>
              : proj.ports.map(p => (
                  <PortChip key={p} port={p} conflictPorts={conflictPorts} tsIp={tsIp} lanIp={lanIp} />
                ))
            }
            <button className="ppm-btn-edit" onClick={startEdit} title="Editar portas"><Icon name="edit" /></button>
          </div>
        )}
      </div>
    </div>
  )
}

export default function ProjectPortsManagerScreen({ active }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs, tsIp, lanIp } = state

  const [projects, setProjects] = useState([])
  const [conflicts, setConflicts] = useState([])
  const [loading, setLoading] = useState(false)
  const [cleaning, setCleaning] = useState(false)
  const [search, setSearch] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const r = await apiFetch('/api/ports/all_projects')
      const d = await r.json()
      setProjects(d.projects || [])
      setConflicts(d.conflicts || [])
    } catch (e) {
      console.error('Erro ao carregar portas:', e)
    } finally {
      setLoading(false)
    }
  }, [])

  const cleanup = useCallback(async () => {
    setCleaning(true)
    try {
      const r = await api('/api/ports/cleanup', {})
      const d = await r.json()
      if (d.removed > 0) await load()
    } catch (e) {
      console.error('Erro ao limpar:', e)
    } finally {
      setCleaning(false)
    }
  }, [load])

  useEffect(() => {
    if (active) load()
  }, [active, load])

  function close() {
    if (activeKey && tabs[activeKey]) dispatch({ type: 'SET_SCREEN', screen: 'chat' })
    else dispatch({ type: 'SET_SCREEN', screen: 'picker' })
  }

  // Conjunto de portas em conflito para destaque visual
  const conflictPorts = new Set(conflicts.map(c => c.port))

  const term = search.trim().toLowerCase()
  const shown = term
    ? projects.filter(p => p.name.toLowerCase().includes(term) || p.key.toLowerCase().includes(term) || p.ports.some(pp => String(pp).includes(term)))
    : projects

  return (
    <div className={'scr' + (active ? ' on' : '')} id="project-ports-manager">
      <div className="top">
        <button onClick={close}>‹ Voltar</button>
        <div className="title">Portas dos Projetos</div>
        <div style={{ display: 'flex', gap: 6 }}>
          <button
            onClick={cleanup}
            disabled={cleaning}
            style={{ background: 'var(--gray)', fontSize: '13px' }}
            title="Remover projetos inexistentes no disco sem porta manual"
          >
            {cleaning ? '…' : <Icon name="eraser" />}
          </button>
          <button onClick={load} style={{ background: 'var(--gray)' }} title="Recarregar"><Icon name="refresh" /></button>
        </div>
      </div>

      <div className="pad" style={{ flex: 1, overflow: 'auto', display: 'flex', flexDirection: 'column', gap: '10px' }}>

        {/* Info Tailscale */}
        <div className="ppm-info-bar">
          <span>
            {tsIp
              ? <><span className="ppm-dot-green" /> Tailscale: <b>{tsIp}</b></>
              : <><span className="ppm-dot-red" /> Tailscale não detectado</>
            }
          </span>
          {lanIp && <span style={{ color: 'var(--muted)', fontSize: '12px' }}>LAN: {lanIp}</span>}
        </div>

        {/* Avisos de conflito */}
        {conflicts.length > 0 && (
          <div className="ppm-conflict-banner">
            <div style={{ fontWeight: 700, marginBottom: 4 }}><Icon name="warn" /> {conflicts.length} conflito(s) de porta</div>
            {conflicts.map(c => (
              <div key={c.port} style={{ fontSize: '13px' }}>
                :{c.port} → {c.keys.map(k => projects.find(p => p.key === k)?.name || pathBasename(k) || k).join(', ')}
              </div>
            ))}
          </div>
        )}

        {/* Busca */}
        <input
          className="txt"
          placeholder="filtrar por projeto ou porta..."
          value={search}
          onChange={e => setSearch(e.target.value)}
          style={{ borderRadius: '10px' }}
        />

        {loading && <div style={{ color: 'var(--muted)', fontSize: '14px' }}><Icon name="working" /> Carregando...</div>}

        {!loading && shown.length === 0 && (
          <div style={{ color: 'var(--muted)', fontSize: '14px' }}>Nenhum projeto encontrado.</div>
        )}

        {shown.map(proj => (
          <ProjectRow
            key={proj.key}
            proj={proj}
            conflictPorts={conflictPorts}
            tsIp={tsIp}
            lanIp={lanIp}
            onSaved={load}
          />
        ))}
      </div>
    </div>
  )
}
