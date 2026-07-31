import React, { useState, useRef, useEffect } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import { copyToClipboard } from '../../utils/clipboard'

/**
 * Exibe as portas detectadas do projeto ativo como chips clicáveis.
 * Clicar numa porta abre um mini-modal: PC (localhost) ou Mobile (Tailscale).
 * Quando nenhuma porta é encontrada, mostra botão "+ porta" para entrada manual.
 */

export function PortOpenModal({ port, tsIp, lanIp, onClose }) {
  const ref = useRef(null)
  const [copied, setCopied] = useState(false)

  // Fecha ao clicar fora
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

  // Fecha com Escape
  useEffect(() => {
    function onKey(e) { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const mobileIp = tsIp || lanIp

  function open(url) {
    window.open(url, '_blank', 'noopener,noreferrer')
    onClose()
  }

  // Melhoria 1: copiar URL mobile (ou local se não houver)
  async function handleCopy() {
    const url = mobileIp ? `http://${mobileIp}:${port}` : `http://localhost:${port}`
    const ok = await copyToClipboard(url)
    if (ok) {
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    }
  }

  return (
    <div className="port-modal-overlay">
      <div className="port-modal" ref={ref}>
        <div className="port-modal-title">🔌 Abrir :{port}</div>
        <button
          className="port-modal-btn"
          onClick={() => open(`http://localhost:${port}`)}
        >
          <span className="port-modal-icon">💻</span>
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
          <span className="port-modal-icon">📱</span>
          <span>
            <div className="port-modal-label">
              Mobile {tsIp ? '(Tailscale)' : lanIp ? '(LAN)' : ''}
            </div>
            <div className="port-modal-sub">
              {mobileIp ? `${mobileIp}:${port}` : 'Tailscale não detectado'}
            </div>
          </span>
        </button>
        {/* Melhoria 1: botão copiar URL */}
        <button
          className={`port-copy-btn${copied ? ' copied' : ''}`}
          onClick={handleCopy}
        >
          {copied ? '✓ Copiado' : `📋 Copiar URL ${mobileIp ? 'mobile' : 'local'}`}
        </button>
        <button className="port-modal-close" onClick={onClose}>✕ Fechar</button>
      </div>
    </div>
  )
}

export default function ProjectPortsBar() {
  const { state, dispatch } = useApp()
  const { activeKey, tabs, tsIp, lanIp } = state

  const tab = tabs[activeKey]
  const ports = tab?.ports || []

  const [adding, setAdding] = useState(false)
  const [inputVal, setInputVal] = useState('')
  const [saving, setSaving] = useState(false)
  const [openModal, setOpenModal] = useState(null) // porta aberta no modal
  const inputRef = useRef(null)

  // Melhoria 4: health das portas
  const [portHealth, setPortHealth] = useState({}) // { [port]: true|false|undefined }

  // Melhoria 3: histórico de portas
  const [portHistory, setPortHistory] = useState([])

  // Melhoria 3: detectar portas em execução
  const [detecting, setDetecting] = useState(false)
  const [detected, setDetected] = useState(null) // null | porta[]

  // foca o input quando abre
  useEffect(() => {
    if (adding && inputRef.current) inputRef.current.focus()
  }, [adding])

  // Melhoria 3: busca histórico ao abrir input
  useEffect(() => {
    if (!adding || !activeKey) return
    apiFetch('/api/ports/history?key=' + encodeURIComponent(activeKey))
      .then(r => r.json())
      .then(j => setPortHistory(j.ports || []))
      .catch(() => {})
  }, [adding, activeKey])

  // Melhoria 4: busca health ao montar / trocar de aba
  useEffect(() => {
    if (!activeKey) return
    let alive = true
    function fetchHealth() {
      apiFetch('/api/ports/health?key=' + encodeURIComponent(activeKey))
        .then(r => r.json())
        .then(j => { if (alive) setPortHealth(j.health || {}) })
        .catch(() => {})
    }
    fetchHealth()
    const tid = setInterval(fetchHealth, 15000)
    return () => { alive = false; clearInterval(tid) }
  }, [activeKey])

  // Melhoria 3: detectar portas
  async function handleDetect() {
    if (!activeKey) return
    setDetecting(true)
    try {
      const r = await apiFetch('/api/ports/detect?key=' + encodeURIComponent(activeKey))
      const j = await r.json()
      const found = (j.ports || []).filter(p => !ports.includes(p))
      setDetected(found)
    } catch {}
    setDetecting(false)
  }

  // Melhoria 3: salvar portas detectadas
  async function saveDetected() {
    if (!detected || !detected.length) { setDetected(null); return }
    const merged = [...new Set([...ports, ...detected])]
    setSaving(true)
    try {
      await api('/api/ports/project', { key: activeKey, ports: merged })
      dispatch({ type: 'UPDATE_TAB_PORTS', key: activeKey, ports: merged })
    } catch {}
    setSaving(false)
    setDetected(null)
  }

  async function handleSave() {
    const raw = inputVal.trim()
    if (!raw) { setAdding(false); return }

    // aceita "3000", "3000,8080", "3000 8080"
    const parsed = raw
      .split(/[\s,;]+/)
      .map(s => parseInt(s, 10))
      .filter(n => !isNaN(n) && n > 0 && n < 65536)

    if (!parsed.length) { setAdding(false); setInputVal(''); return }

    // Mantém portas existentes + adiciona novas (portas manuais nunca somem)
    const existing = ports || []
    const merged = [...new Set([...existing, ...parsed])]

    setSaving(true)
    try {
      await api('/api/ports/project', { key: activeKey, ports: merged })
      dispatch({ type: 'UPDATE_TAB_PORTS', key: activeKey, ports: merged })
    } catch (e) {
      console.error('Erro ao salvar portas:', e)
    } finally {
      setSaving(false)
      setAdding(false)
      setInputVal('')
    }
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter') handleSave()
    if (e.key === 'Escape') { setAdding(false); setInputVal('') }
  }

  // Melhoria 2: remover porta individual
  async function removePort(port) {
    const newPorts = ports.filter(p => p !== port)
    try {
      await api('/api/ports/project', { key: activeKey, ports: newPorts })
      dispatch({ type: 'UPDATE_TAB_PORTS', key: activeKey, ports: newPorts })
    } catch (e) {
      console.error('Erro ao remover porta:', e)
    }
  }

  // Melhoria 4: ponto de health
  function HealthDot({ port }) {
    const status = portHealth[port]
    if (status === undefined) return <span className="port-health-dot" style={{ background: 'var(--gray2)' }} title="Verificando…" />
    return <span className="port-health-dot" style={{ background: status ? 'var(--green)' : 'var(--red)' }} title={status ? 'Online' : 'Offline'} />
  }

  // Melhoria 6: banner de sugestão de porta
  const portSuggestions = state.portSuggestions || {}
  const suggestedPorts = portSuggestions[activeKey]

  async function saveSuggested() {
    if (!suggestedPorts) return
    const merged = [...new Set([...ports, ...suggestedPorts])]
    try {
      await api('/api/ports/project', { key: activeKey, ports: merged })
      dispatch({ type: 'UPDATE_TAB_PORTS', key: activeKey, ports: merged })
    } catch {}
    dispatch({ type: 'DISMISS_PORT_SUGGESTION', key: activeKey })
  }

  // Render do input de adicionar porta com histórico
  function renderAddInput() {
    return (
      <>
        <input
          ref={inputRef}
          className="project-ports-input"
          placeholder="ex: 3000 ou 3000,8080"
          value={inputVal}
          onChange={e => setInputVal(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={saving}
        />
        <button
          className="project-ports-save-btn"
          onClick={handleSave}
          disabled={saving}
        >
          {saving ? '…' : '✓'}
        </button>
        <button
          className="project-ports-cancel-btn"
          onClick={() => { setAdding(false); setInputVal('') }}
          disabled={saving}
        >
          ✕
        </button>
        {portHistory.length > 0 && (
          <div className="port-history-chips">
            <span style={{ fontSize: 11, color: 'var(--muted)' }}>Recentes:</span>
            {portHistory.filter(p => !ports.includes(p)).slice(0, 5).map(p => (
              <button
                key={p}
                className="port-history-chip"
                onClick={() => { setInputVal(String(p)); setTimeout(() => inputRef.current?.focus(), 0) }}
              >
                :{p}
              </button>
            ))}
          </div>
        )}
      </>
    )
  }

  // Projeto sem porta conhecida → botão de adicionar
  if (!ports.length) {
    return (
      <div className="project-ports-bar" style={{ flexDirection: 'column', alignItems: 'flex-start', gap: 6 }}>
        {/* Melhoria 6: banner de sugestão */}
        {suggestedPorts && suggestedPorts.length > 0 && (
          <div className="port-suggestion-banner">
            <span>🔍 Porta {suggestedPorts.map(p => `:${p}`).join(', ')} detectada na conversa</span>
            <button
              style={{ background: 'var(--blue)', color: '#fff', border: 'none', borderRadius: 8, padding: '3px 10px', cursor: 'pointer', fontSize: 12 }}
              onClick={saveSuggested}
            >Salvar</button>
            <button
              style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--muted)', fontSize: 13 }}
              onClick={() => dispatch({ type: 'DISMISS_PORT_SUGGESTION', key: activeKey })}
            >✕</button>
          </div>
        )}
        {/* Melhoria 3: banner de detecção */}
        {detected && detected.length > 0 && (
          <div className="port-suggestion-banner">
            <span>🔍 Porta(s) em execução: {detected.map(p => `:${p}`).join(', ')}</span>
            <button
              style={{ background: 'var(--blue)', color: '#fff', border: 'none', borderRadius: 8, padding: '3px 10px', cursor: 'pointer', fontSize: 12 }}
              onClick={saveDetected}
              disabled={saving}
            >Salvar</button>
            <button
              style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--muted)', fontSize: 13 }}
              onClick={() => setDetected(null)}
            >✕</button>
          </div>
        )}
        {detected !== null && detected.length === 0 && (
          <div className="port-suggestion-banner">
            <span style={{ color: 'var(--muted)' }}>Nenhuma porta em execução detectada.</span>
            <button
              style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--muted)', fontSize: 13 }}
              onClick={() => setDetected(null)}
            >✕</button>
          </div>
        )}
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
          {adding ? (
            <>
              <span className="project-ports-label">🔌</span>
              {renderAddInput()}
            </>
          ) : (
            <>
              <button
                className="project-ports-add-btn"
                onClick={() => setAdding(true)}
                title="Definir porta do projeto manualmente"
              >
                🔌 + porta
              </button>
              {/* Melhoria 3: botão detectar */}
              <button
                className="port-detect-btn"
                onClick={handleDetect}
                disabled={detecting}
                title="Detectar portas em execução"
              >
                {detecting ? '⏳' : '🔍 Detectar'}
              </button>
            </>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="project-ports-bar" style={{ flexDirection: 'column', alignItems: 'flex-start', gap: 6 }}>
      {/* Melhoria 6: banner de sugestão */}
      {suggestedPorts && suggestedPorts.length > 0 && (
        <div className="port-suggestion-banner">
          <span>🔍 Porta {suggestedPorts.map(p => `:${p}`).join(', ')} detectada na conversa</span>
          <button
            style={{ background: 'var(--blue)', color: '#fff', border: 'none', borderRadius: 8, padding: '3px 10px', cursor: 'pointer', fontSize: 12 }}
            onClick={saveSuggested}
          >Salvar</button>
          <button
            style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--muted)', fontSize: 13 }}
            onClick={() => dispatch({ type: 'DISMISS_PORT_SUGGESTION', key: activeKey })}
          >✕</button>
        </div>
      )}
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
        <span className="project-ports-label">🔌</span>
        {ports.map(port => (
          /* Melhoria 2: chip com botão ✕ + Melhoria 4: dot de health */
          <span key={port} className="project-ports-chip-wrap" style={{ display: 'inline-flex', alignItems: 'center', gap: 2 }}>
            <HealthDot port={port} />
            <button
              className="project-ports-chip"
              onClick={() => setOpenModal(port)}
              title={`Abrir :${port}`}
            >
              :{port}
              <button
                className="port-chip-remove"
                onClick={e => { e.stopPropagation(); removePort(port) }}
                title={`Remover porta ${port}`}
              >✕</button>
            </button>
          </span>
        ))}
        <button
          className="project-ports-add-btn project-ports-add-btn--inline"
          onClick={() => setAdding(true)}
          title="Adicionar outra porta"
        >
          +
        </button>
        {/* Melhoria 3: botão detectar */}
        <button
          className="port-detect-btn"
          onClick={handleDetect}
          disabled={detecting}
          title="Detectar portas em execução"
        >
          {detecting ? '⏳' : '🔍'}
        </button>
      </div>
      {/* Melhoria 3: banner de detecção (quando há portas já) */}
      {detected !== null && (
        <div className="port-suggestion-banner">
          {detected.length > 0 ? (
            <>
              <span>🔍 Detectadas: {detected.map(p => `:${p}`).join(', ')}</span>
              <button
                style={{ background: 'var(--blue)', color: '#fff', border: 'none', borderRadius: 8, padding: '3px 10px', cursor: 'pointer', fontSize: 12 }}
                onClick={saveDetected}
                disabled={saving}
              >Salvar</button>
            </>
          ) : (
            <span style={{ color: 'var(--muted)' }}>Nenhuma nova porta detectada.</span>
          )}
          <button
            style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--muted)', fontSize: 13 }}
            onClick={() => setDetected(null)}
          >✕</button>
        </div>
      )}
      {adding && (
        <div className="project-ports-inline-add">
          {renderAddInput()}
        </div>
      )}
      {openModal !== null && (
        <PortOpenModal
          port={openModal}
          tsIp={tsIp}
          lanIp={lanIp}
          onClose={() => setOpenModal(null)}
        />
      )}
    </div>
  )
}
