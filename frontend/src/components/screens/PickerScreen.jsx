import React, { useState, useEffect } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch, T } from '../../api'

export default function PickerScreen({ active }) {
  const { state, dispatch } = useApp()
  const { folders, activeKey, tabs, openingNew } = state
  const [search, setSearch] = useState('')
  const [customPath, setCustomPath] = useState('')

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

  function openSettings() {
    dispatch({ type: 'SET_SCREEN', screen: 'settings' })
  }

  function openPorts() {
    dispatch({ type: 'SET_SCREEN', screen: 'ports' })
  }

  function openUsage() {
    if (window.__openUsage) window.__openUsage()
  }

  const hasActive = activeKey && tabs[activeKey]
  const showBack = hasActive || Object.keys(tabs).length > 0
  const filtered = folders.filter(f => f.name.toLowerCase().includes(search.toLowerCase()))

  return (
    <div className={'scr' + (active ? ' on' : '')} id="picker">
      <div className="top">
        {showBack && (
          <button onClick={back}>‹ Voltar</button>
        )}
        <div className="title">Escolha um projeto (nova aba)</div>
        <button className="red" onClick={shutdown}>⏻ Encerrar</button>
        <button style={{ background: '#2e7d32' }} onClick={restartApp}>🔄 Reiniciar</button>
        <button
          id="usagebtn"
          onClick={openUsage}
          style={{ background: 'var(--gray)', position: 'relative' }}
          title="Ver uso / custo"
        >
          💰
          <span
            id="usagedot"
            style={{
              display: state.usageData.session_usd > 0 ? 'block' : 'none',
              position: 'absolute', top: '2px', right: '2px',
              width: '8px', height: '8px', borderRadius: '50%', background: '#8bc34a'
            }}
          />
        </button>
        <button onClick={openPorts} style={{ background: 'var(--gray)' }} title="Ver portas em uso">🔌</button>
        <button onClick={openSettings} style={{ background: 'var(--gray)' }}>⚙️</button>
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
            {(f.recent ? '⭐ ' : '') + f.name}
          </button>
        ))}
      </div>
      <div className="row">
        <input
          className="txt"
          placeholder="ou cole o caminho de uma pasta..."
          value={customPath}
          onChange={e => setCustomPath(e.target.value)}
        />
        <button onClick={openCustom}>Abrir</button>
      </div>
    </div>
  )
}
