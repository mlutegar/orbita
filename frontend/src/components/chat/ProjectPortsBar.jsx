import React, { useState, useRef, useEffect } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import { copyToClipboard } from '../../utils/clipboard'
import Icon from '../Icon'

/**
 * Exibe as portas detectadas do projeto ativo como chips clicáveis.
 * Clicar numa porta abre um mini-modal: PC (localhost) ou Mobile (Tailscale).
 * Quando nenhuma porta é encontrada, mostra botão "+ porta" para entrada manual.
 *
 * Melhorias incluídas:
 * 1. Copiar URL mobile direto no modal
 * 2. Remover porta individual com undo toast
 * 3. Histórico + detecção automática de portas
 * 4. Health indicator com cor no chip inteiro
 * 5. Auto-detectar ao abrir aba sem portas
 * 6. Notificar (vibrar + toast) quando porta volta online
 * 7. Porta favorita (⭐) salva em localStorage
 * 8. Apelido para porta salvo em localStorage
 * 9. Reordenar com setas ← → no modo edição
 * 10. Nome do serviço por porta conhecida
 */

// ─── Mapa de portas conhecidas → nome do serviço ─────────────────────────────
const SERVICE_NAMES = {
  80: 'HTTP', 443: 'HTTPS', 1080: 'SOCKS', 2222: 'SSH-Alt', 3000: 'React/Node',
  3001: 'React', 3306: 'MySQL', 4000: 'Phoenix', 4200: 'Angular',
  5000: 'Flask', 5001: 'Python', 5173: 'Vite', 5432: 'PostgreSQL',
  6379: 'Redis', 7000: 'Cassandra', 8000: 'FastAPI/Django', 8001: 'API',
  8080: 'HTTP-Alt', 8081: 'HTTP-Alt', 8083: 'HTTP-Alt', 8443: 'HTTPS-Alt',
  8888: 'Jupyter', 9000: 'PHP-FPM', 9200: 'Elasticsearch', 27017: 'MongoDB'
}

// ─── Helpers de localStorage para metadados de porta ─────────────────────────
function getAllMeta() {
  try { return JSON.parse(localStorage.getItem('portMeta') || '{}') } catch { return {} }
}
function getPortMeta(projectKey, port) {
  return getAllMeta()[projectKey]?.[String(port)] || {}
}
function setPortMetaField(projectKey, port, fields) {
  const all = getAllMeta()
  if (!all[projectKey]) all[projectKey] = {}
  all[projectKey][String(port)] = { ...all[projectKey][String(port)], ...fields }
  localStorage.setItem('portMeta', JSON.stringify(all))
}
function removePortMeta(projectKey, port) {
  const all = getAllMeta()
  if (all[projectKey]) delete all[projectKey][String(port)]
  localStorage.setItem('portMeta', JSON.stringify(all))
}
function renamePortMeta(projectKey, oldPort, newPort) {
  const all = getAllMeta()
  if (all[projectKey]?.[String(oldPort)]) {
    all[projectKey][String(newPort)] = all[projectKey][String(oldPort)]
    delete all[projectKey][String(oldPort)]
    localStorage.setItem('portMeta', JSON.stringify(all))
  }
}

// ─── Modal de abertura de porta ───────────────────────────────────────────────
export function PortOpenModal({ port, tsIp, lanIp, label, onClose }) {
  const ref = useRef(null)
  const [copied, setCopied] = useState(false)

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

  function open(url) {
    window.open(url, '_blank', 'noopener,noreferrer')
    onClose()
  }

  async function handleCopy(url) {
    const ok = await copyToClipboard(url)
    if (ok) { setCopied(true); setTimeout(() => setCopied(false), 1500) }
  }

  const localUrl = `http://localhost:${port}`
  const mobileUrl = mobileIp ? `http://${mobileIp}:${port}` : null
  const serviceName = SERVICE_NAMES[port]

  return (
    <div className="port-modal-overlay">
      <div className="port-modal" ref={ref}>
        <div className="port-modal-title">
          <Icon name="plug" /> {label ? `${label} (:${port})` : `:${port}`}
          {serviceName && <span style={{ fontSize: 11, color: 'var(--muted)', marginLeft: 6 }}>{serviceName}</span>}
        </div>
        <button className="port-modal-btn" onClick={() => open(localUrl)}>
          <span className="port-modal-icon"><Icon name="laptop" /></span>
          <span>
            <div className="port-modal-label">Computador</div>
            <div className="port-modal-sub">{localUrl}</div>
          </span>
        </button>
        <button
          className="port-modal-btn"
          disabled={!mobileIp}
          title={!mobileIp ? 'Tailscale / LAN não detectado' : ''}
          onClick={() => mobileUrl && open(mobileUrl)}
        >
          <span className="port-modal-icon"><Icon name="phone" /></span>
          <span>
            <div className="port-modal-label">
              Mobile {tsIp ? '(Tailscale)' : lanIp ? '(LAN)' : ''}
            </div>
            <div className="port-modal-sub">
              {mobileUrl || 'Tailscale não detectado'}
            </div>
          </span>
        </button>

        {/* Cópia rápida de URLs */}
        <div style={{ display: 'flex', gap: 6, marginTop: 4 }}>
          <button
            className={`port-copy-btn${copied === 'local' ? ' copied' : ''}`}
            onClick={() => handleCopy(localUrl)}
            style={{ flex: 1 }}
          >
            {copied === 'local' ? <><Icon name="check" />{" Copiado"}</> : <><Icon name="copy" />{" Copiar local"}</>}
          </button>
          {mobileUrl && (
            <button
              className={`port-copy-btn${copied === 'mobile' ? ' copied' : ''}`}
              onClick={() => handleCopy(mobileUrl)}
              style={{ flex: 1 }}
            >
              {copied === 'mobile' ? <><Icon name="check" />{" Copiado"}</> : <><Icon name="copy" />{" Copiar mobile"}</>}
            </button>
          )}
        </div>
        <button className="port-modal-close" onClick={onClose}><Icon name="x" /> Fechar</button>
      </div>
    </div>
  )
}

// ─── Componente principal ─────────────────────────────────────────────────────
export default function ProjectPortsBar() {
  const { state, dispatch } = useApp()
  const { activeKey, tabs, tsIp, lanIp } = state

  const tab = tabs[activeKey]
  const ports = tab?.ports || []

  // ── Estados básicos ──
  const [adding, setAdding] = useState(false)
  const [inputVal, setInputVal] = useState('')
  const [saving, setSaving] = useState(false)
  const [openModal, setOpenModal] = useState(null)
  const inputRef = useRef(null)

  // ── Modo edição ──
  const [editing, setEditing] = useState(false)
  const [editingPort, setEditingPort] = useState(null)
  const [editVal, setEditVal] = useState('')
  const editInputRef = useRef(null)

  // ── Edição de apelido ──
  const [editingLabel, setEditingLabel] = useState(null) // porta cujo label está sendo editado
  const [labelVal, setLabelVal] = useState('')
  const labelInputRef = useRef(null)

  // ── Health das portas ──
  const [portHealth, setPortHealth] = useState({})
  const prevHealthRef = useRef({})

  // ── Histórico e detecção ──
  const [portHistory, setPortHistory] = useState([])
  const [detecting, setDetecting] = useState(false)
  const [detected, setDetected] = useState(null)

  // ── Undo toast de remoção ──
  const [undoState, setUndoState] = useState(null) // { port, timer }

  // ── Toast de porta online ──
  const [onlineToast, setOnlineToast] = useState(null) // [port, ...]

  // ── Metadados (label, favorite) lidos do localStorage ──
  const [portMeta, setPortMetaState] = useState({})

  // Recarrega metadados quando portas ou projeto mudam
  useEffect(() => {
    if (!activeKey) return
    const meta = {}
    ports.forEach(p => { meta[p] = getPortMeta(activeKey, p) })
    setPortMetaState(meta)
  }, [activeKey, ports.join(',')])

  // ── Foca inputs quando abrem ──
  useEffect(() => { if (adding && inputRef.current) inputRef.current.focus() }, [adding])
  useEffect(() => { if (editingPort !== null && editInputRef.current) editInputRef.current.focus() }, [editingPort])
  useEffect(() => { if (editingLabel !== null && labelInputRef.current) labelInputRef.current.focus() }, [editingLabel])

  // ── Histórico ao abrir input de adição ──
  useEffect(() => {
    if (!adding || !activeKey) return
    apiFetch('/api/ports/history?key=' + encodeURIComponent(activeKey))
      .then(r => r.json())
      .then(j => setPortHistory(j.history || j.ports || []))
      .catch(() => {})
  }, [adding, activeKey])

  // ── Health polling + notificação quando porta volta online ──
  useEffect(() => {
    if (!activeKey) return
    let alive = true
    function fetchHealth() {
      apiFetch('/api/ports/health?key=' + encodeURIComponent(activeKey))
        .then(r => r.json())
        .then(j => {
          if (!alive) return
          const newHealth = j.health || {}
          // Detecta portas que voltaram online
          const cameOnline = Object.entries(newHealth)
            .filter(([p, online]) => online && prevHealthRef.current[String(p)] === false)
            .map(([p]) => Number(p))
          if (cameOnline.length > 0) notifyPortsOnline(cameOnline)
          prevHealthRef.current = Object.fromEntries(
            Object.entries(newHealth).map(([p, v]) => [String(p), v])
          )
          setPortHealth(newHealth)
        })
        .catch(() => {})
    }
    fetchHealth()
    const tid = setInterval(fetchHealth, 15000)
    return () => { alive = false; clearInterval(tid) }
  }, [activeKey])

  // ── Auto-detectar ao abrir aba SEM portas ──
  useEffect(() => {
    if (!activeKey || ports.length > 0) return
    let cancelled = false
    apiFetch('/api/ports/detect?key=' + encodeURIComponent(activeKey))
      .then(r => r.json())
      .then(j => {
        if (cancelled) return
        const found = (j.ports || []).filter(p => !ports.includes(p))
        if (found.length > 0) setDetected(found)
      })
      .catch(() => {})
    return () => { cancelled = true }
  }, [activeKey])

  // ── Notificação de porta online ──
  function notifyPortsOnline(ps) {
    if (navigator.vibrate) navigator.vibrate([100, 50, 100])
    if (Notification.permission === 'granted') {
      new Notification('Porta online!', {
        body: `${ps.map(p => ':' + p).join(', ')} voltou a responder`,
        icon: '/favicon.ico'
      })
    }
    setOnlineToast(ps)
    setTimeout(() => setOnlineToast(null), 5000)
  }

  // ── Pedir permissão de notificação ao entrar em modo edição ──
  function enterEditing() {
    setEditing(true)
    if (Notification.permission === 'default') {
      Notification.requestPermission().catch(() => {})
    }
  }

  // ── Salvar lista de portas via API ──
  async function savePorts(newPorts) {
    await api('/api/ports/project', { key: activeKey, ports: newPorts })
    dispatch({ type: 'UPDATE_TAB_PORTS', key: activeKey, ports: newPorts })
  }

  // ── Detectar portas manualmente ──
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

  // ── Salvar portas detectadas ──
  async function saveDetected() {
    if (!detected?.length) { setDetected(null); return }
    const merged = [...new Set([...ports, ...detected])]
    setSaving(true)
    try { await savePorts(merged) } catch {}
    setSaving(false)
    setDetected(null)
  }

  // ── Adicionar porta(s) manualmente ──
  async function handleSave() {
    const raw = inputVal.trim()
    if (!raw) { setAdding(false); return }
    const parsed = raw
      .split(/[\s,;]+/)
      .map(s => parseInt(s, 10))
      .filter(n => !isNaN(n) && n > 0 && n < 65536)
    if (!parsed.length) { setAdding(false); setInputVal(''); return }
    const merged = [...new Set([...ports, ...parsed])]
    setSaving(true)
    try { await savePorts(merged) } catch (e) { console.error(e) }
    finally { setSaving(false); setAdding(false); setInputVal('') }
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter') handleSave()
    if (e.key === 'Escape') { setAdding(false); setInputVal('') }
  }

  // ── Remover porta com undo ──
  async function removePort(port) {
    // Cancela undo anterior se existir
    if (undoState) {
      clearTimeout(undoState.timer)
      setUndoState(null)
    }
    const newPorts = ports.filter(p => p !== port)
    try { await savePorts(newPorts) } catch (e) { console.error(e); return }
    // Agenda limpeza de metadados após undo expirar
    const timer = setTimeout(() => {
      removePortMeta(activeKey, port)
      setUndoState(null)
    }, 4000)
    setUndoState({ port, timer })
  }

  async function undoRemove() {
    if (!undoState) return
    clearTimeout(undoState.timer)
    const restored = [...ports, undoState.port]
    try { await savePorts(restored) } catch {}
    setUndoState(null)
  }

  // ── Editar número da porta ──
  async function handleEditSave() {
    const raw = editVal.trim()
    const parsed = parseInt(raw, 10)
    if (!raw || isNaN(parsed) || parsed <= 0 || parsed >= 65536) {
      setEditingPort(null); setEditVal(''); return
    }
    if (parsed !== editingPort) {
      const newPorts = ports.map(p => p === editingPort ? parsed : p)
      const deduped = [...new Set(newPorts)]
      renamePortMeta(activeKey, editingPort, parsed)
      try { await savePorts(deduped) } catch (e) { console.error(e) }
    }
    setEditingPort(null); setEditVal('')
  }

  function handleEditKeyDown(e) {
    if (e.key === 'Enter') handleEditSave()
    if (e.key === 'Escape') { setEditingPort(null); setEditVal('') }
  }

  function startEditPort(port) {
    setEditingPort(port)
    setEditVal(String(port))
    setEditingLabel(null)
  }

  // ── Editar apelido da porta ──
  function startEditLabel(port) {
    setEditingLabel(port)
    setLabelVal(portMeta[port]?.label || '')
    setEditingPort(null)
  }

  function saveLabelEdit() {
    if (editingLabel === null) return
    const trimmed = labelVal.trim()
    setPortMetaField(activeKey, editingLabel, { label: trimmed || undefined })
    setPortMetaState(prev => ({
      ...prev,
      [editingLabel]: { ...prev[editingLabel], label: trimmed || undefined }
    }))
    setEditingLabel(null)
    setLabelVal('')
  }

  function handleLabelKeyDown(e) {
    if (e.key === 'Enter') saveLabelEdit()
    if (e.key === 'Escape') { setEditingLabel(null); setLabelVal('') }
  }

  // ── Favoritar porta ──
  function toggleFavorite(port) {
    const current = portMeta[port]?.favorite
    const newVal = !current
    setPortMetaField(activeKey, port, { favorite: newVal })
    setPortMetaState(prev => ({ ...prev, [port]: { ...prev[port], favorite: newVal } }))
  }

  // ── Reordenar porta (mover esquerda/direita) ──
  async function movePort(port, dir) {
    const idx = ports.indexOf(port)
    if (idx === -1) return
    const newIdx = idx + dir
    if (newIdx < 0 || newIdx >= ports.length) return
    const newPorts = [...ports]
    ;[newPorts[idx], newPorts[newIdx]] = [newPorts[newIdx], newPorts[idx]]
    try { await savePorts(newPorts) } catch {}
  }

  // ── Sugestão de nome do serviço ──
  function getChipLabel(port) {
    const meta = portMeta[port]
    if (meta?.label) return meta.label
    return SERVICE_NAMES[port] || null
  }

  // ── Cor do chip com base no health ──
  function getChipStyle(port) {
    const status = portHealth[port]
    if (status === true) return { background: 'rgba(34,197,94,0.12)', borderColor: 'rgba(34,197,94,0.4)' }
    if (status === false) return { background: 'rgba(239,68,68,0.1)', borderColor: 'rgba(239,68,68,0.35)' }
    return {}
  }

  // ── Sugestões de porta ──
  const portSuggestions = state.portSuggestions || {}
  const suggestedPorts = portSuggestions[activeKey]

  async function saveSuggested() {
    if (!suggestedPorts) return
    const merged = [...new Set([...ports, ...suggestedPorts])]
    try { await savePorts(merged) } catch {}
    dispatch({ type: 'DISMISS_PORT_SUGGESTION', key: activeKey })
  }

  // ── Health dot ──
  function HealthDot({ port }) {
    const status = portHealth[port]
    const bg = status === undefined ? 'var(--gray2)' : status ? 'var(--green)' : 'var(--red)'
    const title = status === undefined ? 'Verificando…' : status ? 'Online' : 'Offline'
    return <span className="port-health-dot" style={{ background: bg }} title={title} />
  }

  // ── Input de adição com histórico ──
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
        <button className="project-ports-save-btn" onClick={handleSave} disabled={saving}>
          {saving ? '…' : <Icon name="check" />}
        </button>
        <button className="project-ports-cancel-btn" onClick={() => { setAdding(false); setInputVal('') }} disabled={saving}>
          <Icon name="x" />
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

  // ─── Render: sem portas ───────────────────────────────────────────────────
  if (!ports.length) {
    return (
      <div className="project-ports-bar" style={{ flexDirection: 'column', alignItems: 'flex-start', gap: 6 }}>
        {suggestedPorts?.length > 0 && (
          <div className="port-suggestion-banner">
            <span><Icon name="search" /> Porta {suggestedPorts.map(p => `:${p}`).join(', ')} detectada na conversa</span>
            <button style={{ background: 'var(--blue)', color: '#fff', border: 'none', borderRadius: 8, padding: '3px 10px', cursor: 'pointer', fontSize: 12 }} onClick={saveSuggested}>Salvar</button>
            <button style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--muted)', fontSize: 13 }} onClick={() => dispatch({ type: 'DISMISS_PORT_SUGGESTION', key: activeKey })}><Icon name="x" /></button>
          </div>
        )}
        {detected?.length > 0 && (
          <div className="port-suggestion-banner">
            <span><Icon name="search" /> Porta(s) em execução: {detected.map(p => `:${p}`).join(', ')}</span>
            <button style={{ background: 'var(--blue)', color: '#fff', border: 'none', borderRadius: 8, padding: '3px 10px', cursor: 'pointer', fontSize: 12 }} onClick={saveDetected} disabled={saving}>Salvar</button>
            <button style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--muted)', fontSize: 13 }} onClick={() => setDetected(null)}><Icon name="x" /></button>
          </div>
        )}
        {detected !== null && detected.length === 0 && (
          <div className="port-suggestion-banner">
            <span style={{ color: 'var(--muted)' }}>Nenhuma porta em execução detectada.</span>
            <button style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--muted)', fontSize: 13 }} onClick={() => setDetected(null)}><Icon name="x" /></button>
          </div>
        )}
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
          {adding ? (
            <>
              <span className="project-ports-label"><Icon name="plug" /></span>
              {renderAddInput()}
            </>
          ) : (
            <>
              <button className="project-ports-add-btn" onClick={() => setAdding(true)} title="Definir porta manualmente">
                <Icon name="plug" /> + porta
              </button>
              <button className="port-detect-btn" onClick={handleDetect} disabled={detecting} title="Detectar portas em execução">
                {detecting ? <Icon name="working" /> : <><Icon name="search" />{" Detectar"}</>}
              </button>
            </>
          )}
        </div>
      </div>
    )
  }

  // ─── Render: com portas ───────────────────────────────────────────────────
  return (
    <div className="project-ports-bar" style={{ flexDirection: 'column', alignItems: 'flex-start', gap: 6 }}>

      {/* Toast: porta voltou online */}
      {onlineToast && (
        <div className="port-online-toast">
          <Icon name="dot-ok" /> {onlineToast.map(p => `:${p}`).join(', ')} online!
          <button onClick={() => setOnlineToast(null)}><Icon name="x" /></button>
        </div>
      )}

      {/* Toast: undo remoção */}
      {undoState && (
        <div className="port-undo-toast">
          <span>:{undoState.port} removida</span>
          <button className="port-undo-btn" onClick={undoRemove}><Icon name="undo" /> Desfazer</button>
          <button onClick={() => { clearTimeout(undoState.timer); removePortMeta(activeKey, undoState.port); setUndoState(null) }}><Icon name="x" /></button>
        </div>
      )}

      {/* Sugestão da conversa */}
      {suggestedPorts?.length > 0 && (
        <div className="port-suggestion-banner">
          <span><Icon name="search" /> Porta {suggestedPorts.map(p => `:${p}`).join(', ')} detectada na conversa</span>
          <button style={{ background: 'var(--blue)', color: '#fff', border: 'none', borderRadius: 8, padding: '3px 10px', cursor: 'pointer', fontSize: 12 }} onClick={saveSuggested}>Salvar</button>
          <button style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--muted)', fontSize: 13 }} onClick={() => dispatch({ type: 'DISMISS_PORT_SUGGESTION', key: activeKey })}><Icon name="x" /></button>
        </div>
      )}

      {/* Lista de chips */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
        <span className="project-ports-label"><Icon name="plug" /></span>

        {ports.map((port, idx) => {
          const meta = portMeta[port] || {}
          const chipLabel = getChipLabel(port)
          const isFav = !!meta.favorite
          const chipStyle = getChipStyle(port)
          const isEditingThisPort = editing && editingPort === port
          const isEditingThisLabel = editing && editingLabel === port

          return (
            <span key={port} className="project-ports-chip-wrap" style={{ display: 'inline-flex', flexDirection: 'column', alignItems: 'center', gap: 2 }}>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 2 }}>
                <HealthDot port={port} />

                {isEditingThisPort ? (
                  /* Input de edição do número */
                  <input
                    ref={editInputRef}
                    className="port-chip-edit-input"
                    value={editVal}
                    onChange={e => setEditVal(e.target.value)}
                    onKeyDown={handleEditKeyDown}
                    onBlur={handleEditSave}
                    style={{ width: 56, fontSize: 12, padding: '2px 4px', borderRadius: 6, border: '1px solid var(--blue)', background: 'var(--bg2)', color: 'var(--fg)' }}
                  />
                ) : (
                  <button
                    className={`project-ports-chip${editing ? ' project-ports-chip--editing' : ''}${isFav ? ' project-ports-chip--fav' : ''}`}
                    style={chipStyle}
                    onClick={() => editing ? startEditPort(port) : setOpenModal(port)}
                    title={editing ? `Clique para editar número` : `Abrir :${port}`}
                  >
                    {isFav && <span style={{ fontSize: 9, marginRight: 2 }}><Icon name="star-fill" /></span>}
                    :{port}
                    <button
                      className="port-chip-remove"
                      onClick={e => { e.stopPropagation(); removePort(port) }}
                      title={`Remover porta ${port}`}
                      style={editing ? { opacity: 1 } : undefined}
                    ><Icon name="x" /></button>
                  </button>
                )}
              </span>

              {/* Apelido / nome do serviço */}
              {isEditingThisLabel ? (
                <input
                  ref={labelInputRef}
                  className="port-label-input"
                  value={labelVal}
                  placeholder="apelido"
                  onChange={e => setLabelVal(e.target.value)}
                  onKeyDown={handleLabelKeyDown}
                  onBlur={saveLabelEdit}
                  style={{ width: 64, fontSize: 10, padding: '1px 4px', borderRadius: 4, border: '1px solid var(--blue)', background: 'var(--bg2)', color: 'var(--fg)', textAlign: 'center' }}
                />
              ) : chipLabel ? (
                <span
                  className="port-service-name"
                  onClick={() => editing && startEditLabel(port)}
                  title={editing ? 'Clique para editar apelido' : chipLabel}
                  style={{ cursor: editing ? 'pointer' : 'default' }}
                >
                  {chipLabel}
                </span>
              ) : editing ? (
                <span
                  className="port-service-name port-service-name--empty"
                  onClick={() => startEditLabel(port)}
                  title="Adicionar apelido"
                >
                  + apelido
                </span>
              ) : null}

              {/* Controles de edição: favorito + setas */}
              {editing && !isEditingThisPort && !isEditingThisLabel && (
                <span style={{ display: 'flex', gap: 2, fontSize: 11 }}>
                  <button
                    className="port-ctrl-btn"
                    onClick={() => toggleFavorite(port)}
                    title={isFav ? 'Remover favorito' : 'Marcar como favorito'}
                  >{isFav ? <Icon name="star-fill" /> : <Icon name="star" />}</button>
                  <button
                    className="port-ctrl-btn"
                    onClick={() => movePort(port, -1)}
                    disabled={idx === 0}
                    title="Mover para esquerda"
                  ><Icon name="arrow-left" /></button>
                  <button
                    className="port-ctrl-btn"
                    onClick={() => movePort(port, 1)}
                    disabled={idx === ports.length - 1}
                    title="Mover para direita"
                  >→</button>
                </span>
              )}
            </span>
          )
        })}

        {/* Botões de controle da barra */}
        {!editing && (
          <button
            className="project-ports-add-btn project-ports-add-btn--inline"
            onClick={() => setAdding(true)}
            title="Adicionar porta"
          >+</button>
        )}

        {editing ? (
          <button
            className="port-edit-done-btn"
            onClick={() => { setEditing(false); setEditingPort(null); setEditVal(''); setEditingLabel(null) }}
            title="Concluir edição"
          ><Icon name="check" /> Concluir</button>
        ) : (
          <button
            className="port-edit-toggle-btn"
            onClick={enterEditing}
            title="Editar / remover portas"
          ><Icon name="edit" /></button>
        )}

        {!editing && (
          <button className="port-detect-btn" onClick={handleDetect} disabled={detecting} title="Detectar portas em execução">
            {detecting ? <Icon name="working" /> : <Icon name="search" />}
          </button>
        )}
      </div>

      {/* Banner de detecção */}
      {detected !== null && (
        <div className="port-suggestion-banner">
          {detected.length > 0 ? (
            <>
              <span><Icon name="search" /> Detectadas: {detected.map(p => `:${p}`).join(', ')}</span>
              <button style={{ background: 'var(--blue)', color: '#fff', border: 'none', borderRadius: 8, padding: '3px 10px', cursor: 'pointer', fontSize: 12 }} onClick={saveDetected} disabled={saving}>Salvar</button>
            </>
          ) : (
            <span style={{ color: 'var(--muted)' }}>Nenhuma nova porta detectada.</span>
          )}
          <button style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--muted)', fontSize: 13 }} onClick={() => setDetected(null)}><Icon name="x" /></button>
        </div>
      )}

      {/* Input inline de adição */}
      {adding && !editing && (
        <div className="project-ports-inline-add">
          {renderAddInput()}
        </div>
      )}

      {/* Modal de abertura */}
      {openModal !== null && (
        <PortOpenModal
          port={openModal}
          tsIp={tsIp}
          lanIp={lanIp}
          label={portMeta[openModal]?.label}
          onClose={() => setOpenModal(null)}
        />
      )}
    </div>
  )
}
