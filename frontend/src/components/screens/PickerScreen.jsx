import React, { useState, useEffect } from 'react'
import { useApp } from '../../context/AppContext'
import { useUiActions } from '../../context/UiActionsContext'
import { api, apiFetch, T } from '../../api'

export default function PickerScreen({ active }) {
  const { state, dispatch } = useApp()
  const { invoke } = useUiActions()
  const { folders, activeKey, tabs } = state
  const [search, setSearch] = useState('')
  const [customPath, setCustomPath] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  const [lastSaved, setLastSaved] = useState('')
  const [saving, setSaving] = useState(false)
  const [defaultParent, setDefaultParent] = useState('')

  // Carrega timestamp do último save ao abrir a tela
  useEffect(() => {
    if (active) fetchLastSaved()
  }, [active])

  async function fetchLastSaved() {
    try {
      const r = await apiFetch('/api/last_saved')
      const d = await r.json()
      if (d.saved_at) setLastSaved(d.saved_at)
    } catch {}
  }

  async function saveStateNow() {
    setSaving(true)
    try {
      const r = await api('/api/save_state', {})
      const d = await r.json()
      if (d.saved_at) setLastSaved(d.saved_at)
    } catch {}
    setSaving(false)
  }

  function formatSavedTime(iso) {
    if (!iso) return ''
    try {
      const d = new Date(iso)
      return d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
    } catch { return iso }
  }

  useEffect(() => {
    if (active) loadProjects()
  }, [active])

  async function loadProjects() {
    const r = await apiFetch('/api/projects')
    const d = await r.json()
    dispatch({ type: 'SET_FOLDERS', folders: d.folders })
    dispatch({ type: 'SET_QUICK_PROMPTS', quickPrompts: d.quick || [] })
    if (d.default_parent) setDefaultParent(d.default_parent)
  }

  function openPath(p) {
    dispatch({ type: 'SET_OPENING_NEW', value: true })
    api('/api/open', { path: p }).catch(() => {})
  }

  function openCustom() {
    const p = customPath.trim()
    if (p) { setCustomPath(''); openPath(p) }
  }

  async function createFolder() {
    const parent = (customPath.trim() || defaultParent).trim()
    if (!parent) { alert('Não foi possível determinar a pasta onde criar.'); return }
    const name = prompt('Nome da nova pasta:')
    if (!name || !name.trim()) return
    if (!confirm(`Criar a pasta "${name.trim()}" em:\n${parent}?`)) return
    try {
      const r = await api('/api/create_folder', { parent_path: parent, name: name.trim() })
      const d = await r.json()
      if (d.ok) {
        setCustomPath('')
        await loadProjects()
        openPath(d.path)
      } else {
        alert('Erro: ' + (d.error || 'não foi possível criar a pasta'))
      }
    } catch {
      alert('Erro ao criar a pasta.')
    }
  }

  function back() {
    if (activeKey && tabs[activeKey]) dispatch({ type: 'SET_SCREEN', screen: 'chat' })
  }

  function shutdown() {
    if (!confirm('Encerrar a aplicação? O servidor no PC vai desligar e você precisará iniciá-lo de novo.')) return
    api('/api/shutdown', {}).catch(() => {})
    document.body.innerHTML = '<div style="padding:40px;text-align:center;font-size:22px;color:#e8eaf0">⏻ Aplicação encerrada.<br><br>Você já pode fechar esta aba.</div>'
  }

  function restartApp() {
    if (!confirm('Reiniciar a aplicação? O servidor vai recarregar com as últimas alterações.')) return
    api('/api/restart', {}).catch(() => {})
    document.body.innerHTML = '<div id="restartmsg" style="padding:40px;text-align:center;font-size:22px;color:#e8eaf0">🔄 Reiniciando...<br><br><span style="font-size:16px;color:#8bc34a">Reconectando automaticamente...</span></div>'
    const deadline = Date.now() + 120_000  // 2 minutos
    function pollRestart() {
      if (Date.now() > deadline) {
        document.body.innerHTML = '<div style="padding:40px;text-align:center;font-size:18px;color:#ef4444">❌ Não foi possível reconectar ao servidor.<br><br><button onclick="location.reload()" style="margin-top:16px;padding:10px 24px;font-size:16px;background:#3b82f6;color:#fff;border:none;border-radius:10px;cursor:pointer">Tentar novamente</button></div>'
        return
      }
      fetch('/api/projects?t=' + encodeURIComponent(T))
        .then(() => location.reload())
        .catch(() => setTimeout(pollRestart, 1500))
    }
    setTimeout(pollRestart, 1000)
  }

  function openUsage() {
    invoke('openUsage')
  }

  const hasActive = activeKey && tabs[activeKey]
  const showBack = hasActive || Object.keys(tabs).length > 0
  const filtered = folders.filter(f => f.name.toLowerCase().includes(search.toLowerCase()))

  function closeMenu() { setMenuOpen(false) }

  return (
    <div className={'scr' + (active ? ' on' : '')} id="picker">
      <div className="top">
        {showBack && (
          <button className="icon-btn" onClick={back} style={{ fontSize: '20px', fontWeight: 700 }}>‹</button>
        )}
        <div className="title">Projetos</div>
        <button className="icon-btn" onClick={openUsage} title="Ver uso / custo">💰</button>
        <button
          className="icon-btn"
          onClick={() => setMenuOpen(true)}
          title="Mais opções"
          style={{ fontWeight: 700, fontSize: '20px' }}
        >⋮</button>
      </div>

      {menuOpen && (
        <div className="menu-overlay" onClick={closeMenu}>
          <div className="menu-sheet" onClick={e => e.stopPropagation()}>
            <div className="menu-handle" />
            <button
              className="menu-item"
              onClick={() => { closeMenu(); dispatch({ type: 'SET_SCREEN', screen: 'settings' }) }}
            >
              ⚙️ Configurações
            </button>
            <button
              className="menu-item"
              onClick={() => { closeMenu(); dispatch({ type: 'SET_SCREEN', screen: 'ports' }) }}
            >
              🔌 Portas do sistema
            </button>
            <button
              className="menu-item"
              onClick={() => { closeMenu(); dispatch({ type: 'SET_SCREEN', screen: 'project_ports' }) }}
            >
              📋 Portas dos projetos
            </button>
            <button
              className="menu-item"
              onClick={() => { closeMenu(); saveStateNow() }}
            >
              💾 Salvar estado agora
            </button>
            <button
              className="menu-item menu-item--warn"
              onClick={() => { closeMenu(); restartApp() }}
            >
              🔄 Reiniciar aplicação
            </button>
            <button
              className="menu-item menu-item--danger"
              onClick={() => { closeMenu(); shutdown() }}
            >
              ⏻ Encerrar aplicação
            </button>
          </div>
        </div>
      )}

      {/* Indicador de último save */}
      <div style={{ textAlign: 'center', fontSize: '11px', color: 'var(--muted)', padding: '2px 0 4px' }}>
        {saving
          ? '💾 Salvando...'
          : lastSaved
            ? `✅ Estado salvo às ${formatSavedTime(lastSaved)}`
            : '⚠️ Estado ainda não salvo nesta sessão'}
      </div>

      <div className="pad">
        <input
          className="txt"
          placeholder="🔎 buscar projeto..."
          value={search}
          onChange={e => setSearch(e.target.value)}
        />
      </div>

      <div className="projlist">
        {filtered.map(f => (
          <button key={f.path} onClick={() => openPath(f.path)}>
            <span>{f.recent ? '⭐' : '📁'}</span>
            <span style={{ flex: 1 }}>{f.name}</span>
          </button>
        ))}
      </div>

      <div className="row">
        <input
          className="txt"
          placeholder="ou cole o caminho de uma pasta..."
          value={customPath}
          onChange={e => setCustomPath(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && openCustom()}
        />
        <button onClick={openCustom} style={{ background: 'var(--purple)', padding: '0 18px' }}>Abrir</button>
        <button onClick={createFolder} title="Criar nova pasta" style={{ background: 'var(--green, #22c55e)', padding: '0 16px' }}>➕ Nova pasta</button>
      </div>
    </div>
  )
}
