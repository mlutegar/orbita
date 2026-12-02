import React, { useState, useRef, useEffect } from 'react'
import { useApp } from '../../context/AppContext'
import { useUiActions } from '../../context/UiActionsContext'
import { T } from '../../api'
import Icon from '../Icon'

/**
 * SessionFilesPanel — dois modos:
 *   inline=false (padrão): chip compacto 📁N com popover
 *   inline=true: lista flat direto (para uso dentro do GlobalMenu)
 */
export default function SessionFilesPanel({ inline = false, onAction }) {
  const { state } = useApp()
  const { invoke } = useUiActions()
  const { activeKey, tabs } = state
  const activeTab = activeKey ? tabs[activeKey] : null
  const files = activeTab?.sessionFiles || []
  const [open, setOpen] = useState(false)
  const [missing, setMissing] = useState({})   // path -> true se não existe mais
  const wrapRef = useRef(null)

  // Verifica existência dos arquivos quando a lista é exibida.
  useEffect(() => {
    if (!activeKey) return
    const show = inline || open
    if (!show || !files.length) return
    let cancelled = false
    ;(async () => {
      const results = {}
      await Promise.all(files.map(async (f) => {
        try {
          const r = await fetch(`/api/file_exists?key=${encodeURIComponent(activeKey)}&path=${encodeURIComponent(f.path)}&t=${encodeURIComponent(T)}`)
          const j = await r.json()
          if (!j.exists) results[f.path] = true
        } catch {}
      }))
      if (!cancelled) setMissing(results)
    })()
    return () => { cancelled = true }
  }, [activeKey, open, inline, files.length]) // eslint-disable-line react-hooks/exhaustive-deps

  // Fecha ao clicar fora (modo chip)
  useEffect(() => {
    if (inline || !open) return
    function handleClick(e) {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) setOpen(false)
    }
    document.addEventListener('mousedown', handleClick)
    return () => document.removeEventListener('mousedown', handleClick)
  }, [open, inline])

  // Fecha ao trocar de aba (modo chip)
  useEffect(() => { if (!inline) setOpen(false) }, [activeKey, inline])

  if (!files.length) return null

  const openPreview = (f) => {
    invoke('openFilePreview', f.path, activeKey, f.name)
    onAction?.()
  }

  const fileRow = (f, i) => {
    const downloadUrl = `/api/download?key=${encodeURIComponent(activeKey)}&path=${encodeURIComponent(f.path)}&t=${encodeURIComponent(T)}`
    const isEdit = f.tool === 'Edit' || f.tool === 'MultiEdit' || f.tool === 'str_replace_editor'
    const gone = !!missing[f.path]
    const icon = gone ? 'warn' : (f.isPlan ? 'copy' : (isEdit ? 'edit' : 'file'))
    return (
      <div
        key={i}
        className={'sf-row' + (f.isPlan ? ' sf-row--plan' : '') + (inline ? ' sf-row--inline' : '')}
        style={gone ? { opacity: 0.5 } : undefined}
      >
        <span className="sf-icon"><Icon name={icon} /></span>
        <span
          className="sf-name"
          title={gone ? `${f.path} (arquivo não encontrado)` : f.path}
          style={gone ? { textDecoration: 'line-through' } : undefined}
          onClick={() => !gone && openPreview(f)}
        >
          {f.name}
        </span>
        {!gone && (
          <a href={downloadUrl} download={f.name} className="sf-dl" title="Baixar" onClick={e => e.stopPropagation()}><Icon name="download" /></a>
        )}
      </div>
    )
  }

  // ── Modo inline (dentro do GlobalMenu) ──────────────────────
  if (inline) {
    return (
      <div className="sf-inline">
        <div className="menu-section-title">Arquivos desta sessão</div>
        {files.map(fileRow)}
      </div>
    )
  }

  // ── Modo chip com popover ────────────────────────────────────
  return (
    <div className="sf-wrap" ref={wrapRef}>
      <button
        className={'sf-chip' + (open ? ' sf-chip--open' : '')}
        onClick={() => setOpen(o => !o)}
        title="Arquivos desta sessão"
      >
        <Icon name="folder" /> <span className="sf-count">{files.length}</span>
      </button>

      {open && (
        <div className="sf-popover">
          <div className="sf-popover-title">Arquivos desta sessão</div>
          {files.map(fileRow)}
        </div>
      )}
    </div>
  )
}
