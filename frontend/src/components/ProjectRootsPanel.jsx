import React, { useCallback, useEffect, useState } from 'react'
import { api, apiFetch } from '../api'
import { useApp } from '../context/AppContext'
import FolderBrowserModal from './FolderBrowserModal'

/** Settings → "Pastas de projetos": listar, adicionar e remover raízes de busca. */
export default function ProjectRootsPanel() {
  const { dispatch } = useApp()
  const [roots, setRoots] = useState([])
  const [suggestions, setSuggestions] = useState([])
  const [browsing, setBrowsing] = useState(false)
  const [msg, setMsg] = useState('')

  const load = useCallback(async () => {
    try {
      const r = await apiFetch('/api/scan_roots')
      const d = await r.json()
      setRoots(d.roots || []); setSuggestions(d.suggestions || [])
    } catch { setMsg('Não foi possível carregar as pastas.') }
  }, [])
  useEffect(() => { load() }, [load])

  async function refreshProjects() {
    try {
      const r = await apiFetch('/api/projects'); const d = await r.json()
      dispatch({ type: 'SET_FOLDERS', folders: d.folders })
    } catch {}
  }
  async function add(path) {
    setMsg('')
    const r = await api('/api/add_scan_root', { path })
    if (!r.ok) { const d = await r.json().catch(() => ({})); setMsg(d.error || 'Não foi possível adicionar.'); return }
    await load(); refreshProjects()
  }
  async function remove(path) {
    await api('/api/remove_scan_root', { path })
    await load(); refreshProjects()
  }

  const pending = suggestions.filter(s => !roots.some(r => r.path.toLowerCase() === s.toLowerCase()))
  return (
    <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px' }}>
      <h3 style={{ margin: '0 0 6px 0' }}>Pastas de projetos</h3>
      <p style={{ fontSize: 12, color: 'var(--muted)', margin: '0 0 10px' }}>
        As subpastas delas aparecem em “Nas suas pastas de projetos”, na tela Projetos.
      </p>

      {roots.length === 0 && <div style={{ fontSize: 13, color: 'var(--muted)', marginBottom: 8 }}>Nenhuma pasta configurada.</div>}
      {roots.map(r => (
        <div key={r.path} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '6px 0' }}>
          <code style={{ flex: 1, fontSize: 12, wordBreak: 'break-all', opacity: r.exists ? 1 : .5 }}>
            {r.path}{r.exists ? '' : ' (não encontrada)'}
          </code>
          <button className="confirm-btn" style={{ padding: '4px 10px', fontSize: 12 }} onClick={() => remove(r.path)}
                  aria-label={'Remover ' + r.path}>Remover</button>
        </div>
      ))}

      {pending.length > 0 && (
        <div style={{ marginTop: 8, fontSize: 12, color: 'var(--muted)' }}>
          Encontradas neste computador:
          {pending.map(s => (
            <button key={s} className="confirm-btn" style={{ margin: '4px 6px 0 0', padding: '4px 10px', fontSize: 12 }}
                    onClick={() => add(s)}>+ {s}</button>
          ))}
        </div>
      )}

      {msg && <div style={{ color: 'var(--red, #f87171)', fontSize: 13, marginTop: 8 }}>{msg}</div>}
      <button className="confirm-btn confirm-btn--primary" style={{ marginTop: 12 }} onClick={() => setBrowsing(true)}>
        + Adicionar pasta…
      </button>

      {browsing && (
        <FolderBrowserModal mode="root" onClose={() => setBrowsing(false)} onAddRoot={add} />
      )}
    </div>
  )
}
