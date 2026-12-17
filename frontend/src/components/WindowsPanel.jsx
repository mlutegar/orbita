import React, { useEffect, useState, useCallback } from 'react'
import Icon from './Icon'
import useNativeWindows from '../hooks/useNativeWindows'
import { WINDOW_ID } from '../utils/windowScope'
import { listWindows, focusWindow, closeWindow, setRestoreWindows } from '../utils/nativeWindows'

/**
 * P1.4 — "Janelas": lista as janelas nativas do Órbita (todas no MESMO backend), alterna entre
 * elas, abre uma nova e fecha uma específica. Fechar uma janela NÃO encerra o Órbita nem
 * interrompe execuções; para encerrar de vez use "Encerrar aplicação" (ou Sair na bandeja).
 * Abre por `orbita-open-windows` (menu ☰ > Janelas).
 */
export default function WindowsPanel() {
  const { available, openNew } = useNativeWindows()
  const [open, setOpen] = useState(false)
  const [data, setData] = useState(null)
  const [busy, setBusy] = useState(false)

  const refresh = useCallback(async () => { const d = await listWindows(); if (d) setData(d) }, [])
  // Ctrl/Cmd+N (useKeyboardShortcuts): tratado AQUI, uma única vez, para não abrir N janelas.
  useEffect(() => {
    window.__orbitaNativeWindows = available
    if (!available) return
    const onNew = () => { openNew() }
    window.addEventListener('orbita-new-window', onNew)
    return () => { window.removeEventListener('orbita-new-window', onNew); window.__orbitaNativeWindows = false }
  }, [available, openNew])
  useEffect(() => {
    const on = () => setOpen(true)
    window.addEventListener('orbita-open-windows', on)
    return () => window.removeEventListener('orbita-open-windows', on)
  }, [])
  useEffect(() => {
    if (!open) return
    refresh()
    const t = setInterval(refresh, 3000)
    const esc = e => { if (e.key === 'Escape') setOpen(false) }
    window.addEventListener('keydown', esc)
    return () => { clearInterval(t); window.removeEventListener('keydown', esc) }
  }, [open, refresh])

  if (!open || !available) return null
  const wins = data?.windows || []
  const act = async fn => { setBusy(true); try { await fn() } finally { setBusy(false); refresh() } }
  const full = data && wins.length >= data.max

  return (
    <div className="modal-overlay confirm-overlay" onClick={() => setOpen(false)}>
      <div className="confirm-box" role="dialog" aria-modal="true" aria-label="Janelas do Órbita"
           style={{ maxWidth: 520, width: '92vw' }} data-testid="windows-panel" onClick={e => e.stopPropagation()}>
        <div className="confirm-title"><Icon name="layers" /> Janelas</div>
        <div className="confirm-msg" style={{ fontSize: 13, opacity: 0.8 }}>
          Todas usam o mesmo Órbita (projetos, conversas e execuções). Fechar uma janela não interrompe nada.
        </div>
        <div role="list" style={{ margin: '10px 0', display: 'flex', flexDirection: 'column', gap: 6, maxHeight: '45vh', overflowY: 'auto' }}>
          {wins.map(w => (
            <div key={w.id} role="listitem" data-testid="windows-row" data-window-id={w.id}
                 style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '8px 10px', border: '1px solid var(--z700)', borderRadius: 8 }}>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {w.name || 'Sem conversa selecionada'}
                </div>
                <div style={{ fontSize: 12, opacity: 0.7, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {w.project ? w.project + ' · ' : ''}{w.primary ? 'principal' : 'secundária'}
                  {w.id === WINDOW_ID ? ' · esta janela' : ''}{w.hidden ? ' · oculta' : ''}
                </div>
              </div>
              {w.id !== WINDOW_ID && (
                <button className="confirm-btn" disabled={busy} data-testid="windows-focus"
                        onClick={() => act(() => focusWindow(w.id))}>{w.hidden ? 'Mostrar' : 'Alternar'}</button>
              )}
              {!(w.primary && w.hidden) && (
                <button className="confirm-btn" disabled={busy} data-testid="windows-close"
                        title={w.primary ? 'Esconde a janela principal; o Órbita continua na bandeja' : 'Fecha só esta janela'}
                        onClick={() => act(() => closeWindow(w.id))}>Fechar</button>
              )}
            </div>
          ))}
          {!wins.length && <div style={{ opacity: 0.7 }}>Carregando…</div>}
        </div>
        <label style={{ display: 'flex', gap: 8, alignItems: 'center', fontSize: 13, margin: '6px 0' }}>
          <input type="checkbox" checked={!!data?.restore} data-testid="windows-restore"
                 onChange={e => act(() => setRestoreWindows(e.target.checked))} />
          Restaurar as janelas da última utilização ao abrir o Órbita (só a visualização; nenhum prompt é reenviado)
        </label>
        <div className="confirm-actions" style={{ marginTop: 12 }}>
          <button className="confirm-btn" onClick={() => setOpen(false)}>Fechar painel</button>
          <button className="confirm-btn confirm-btn--primary" disabled={busy || full} data-testid="windows-new"
                  onClick={() => act(openNew)}>{full ? 'Limite atingido' : 'Nova janela'}</button>
        </div>
      </div>
    </div>
  )
}
