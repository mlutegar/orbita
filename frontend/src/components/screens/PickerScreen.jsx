import React, { useState, useEffect } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch, T } from '../../api'

export default function PickerScreen({ active }) {
  const { state, dispatch } = useApp()
  const { folders, activeKey, tabs, openingNew } = state
  const [search, setSearch] = useState('')
  const [customPath, setCustomPath] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)

  useEffect(() => {
    if (active) loadProjects()
  }, [active])

  async function loadProjects() {
    const r = await apiFetch('/api/projects')
    const d = await r.json()
    dispatch({ type: 'SET_FOLDERS', folders: d.folders })
    dispatch({ type: 'SET_QUICK_PROMPTS', quickPrompts: d.quick || [] })
  }

  function openPath(p) {
    dispatch({ type: 'SET_OPENING_NEW', value: true })
    api('/api/open', { path: p }).catch(() => {})
  }

  function openCustom() {
    const p = customPath.trim()
    if (p) { setCustomPath(''); openPath(p) }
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
    function pollRestart() {
      fetch('/api/projects?t=' + encodeURIComponent(T))
        .then(() => location.reload())
        .catch(() => setTimeout(pollRestart, 1500))
    }
    setTimeout(pollRestart, 1000)
  }

  function openUsage() {
    if (window.__openUsage) window.__openUsage()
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
              🔌 Portas em uso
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
      </div>
    </div>
  )
}
