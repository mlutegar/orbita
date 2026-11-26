import React, { useEffect, useRef, useState } from 'react'
import { useUiActions } from '../context/UiActionsContext'

/**
 * Diálogo de confirmação global do app — substitui os `window.confirm`/`prompt`
 * nativos (que no PWA do iPhone ficam inconsistentes e fora do tema).
 *
 * Uso (de qualquer lugar que tenha `useUiActions`):
 *   const ok = await invoke('confirm', { title, message, danger: true })
 *   // com input de texto:
 *   const nome = await invoke('confirm', { title, input: { placeholder } })
 *   // → retorna a string digitada (ou null se cancelado)
 *
 * Sem input, resolve `true`/`false`. É sempre montado no App, então `invoke`
 * nunca cai no caminho órfão.
 */
export default function ConfirmDialog() {
  const { register } = useUiActions()
  const [dlg, setDlg] = useState(null)
  const [value, setValue] = useState('')
  const resolveRef = useRef(null)
  const firstFieldRef = useRef(null)

  useEffect(() => register('confirm', (opts = {}) => new Promise(resolve => {
    resolveRef.current = resolve
    setValue(opts.input?.defaultValue || '')
    setDlg({
      title: opts.title || 'Confirmar',
      message: opts.message || '',
      confirmLabel: opts.confirmLabel || 'Confirmar',
      cancelLabel: opts.cancelLabel || 'Cancelar',
      danger: !!opts.danger,
      input: opts.input || null,
    })
  })), [register])

  const finish = (ok) => {
    const resolve = resolveRef.current
    resolveRef.current = null
    const hasInput = !!dlg?.input
    setDlg(null)
    // input: resolve a string (ou null); senão, boolean.
    resolve?.(hasInput ? (ok ? value.trim() : null) : ok)
  }

  // Foco inicial no 1º campo + Esc cancela.
  useEffect(() => {
    if (!dlg) return
    const t = setTimeout(() => firstFieldRef.current?.focus(), 20)
    const onKey = e => { if (e.key === 'Escape') { e.preventDefault(); finish(false) } }
    window.addEventListener('keydown', onKey)
    return () => { clearTimeout(t); window.removeEventListener('keydown', onKey) }
  }, [dlg]) // eslint-disable-line react-hooks/exhaustive-deps

  if (!dlg) return null

  return (
    <div className="modal-overlay confirm-overlay" onClick={() => finish(false)}>
      <div
        className="confirm-box"
        role="alertdialog"
        aria-modal="true"
        aria-label={dlg.title}
        onClick={e => e.stopPropagation()}
      >
        <div className="confirm-title">{dlg.title}</div>
        {dlg.message && <div className="confirm-msg">{dlg.message}</div>}
        {dlg.input && (
          <input
            ref={!dlg.input ? null : firstFieldRef}
            className="confirm-input"
            type="text"
            placeholder={dlg.input.placeholder || ''}
            value={value}
            onChange={e => setValue(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); finish(true) } }}
          />
        )}
        <div className="confirm-actions">
          <button className="confirm-btn confirm-btn--cancel" onClick={() => finish(false)}>
            {dlg.cancelLabel}
          </button>
          <button
            ref={dlg.input ? null : firstFieldRef}
            className={'confirm-btn ' + (dlg.danger ? 'confirm-btn--danger' : 'confirm-btn--primary')}
            onClick={() => finish(true)}
          >
            {dlg.confirmLabel}
          </button>
        </div>
      </div>
    </div>
  )
}
