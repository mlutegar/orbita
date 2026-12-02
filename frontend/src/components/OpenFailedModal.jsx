import React from 'react'
import { useApp } from '../context/AppContext'
import Icon from './Icon'

/**
 * Aviso global quando uma aba NÃO pôde abrir (Claude Code não encontrado, sem login,
 * pasta não permitida, erro do SDK): motivo em português claro + próximo passo.
 * Aparece no PC e no celular (o servidor manda o evento `open_failed` a todos).
 */
export default function OpenFailedModal() {
  const { state, dispatch } = useApp()
  const f = state.openFailed
  if (!f) return null
  const close = () => dispatch({ type: 'SET_OPEN_FAILED', value: null })
  const goSettings = () => { close(); dispatch({ type: 'SET_SCREEN', screen: 'settings' }) }
  const folder = f.code === 'folder_not_allowed' || f.code === 'folder_invalid'
  return (
    <div className="modal-overlay confirm-overlay" onClick={close}>
      <div className="confirm-box" role="alertdialog" aria-modal="true" aria-label={f.title}
           style={{ maxWidth: 420 }} onClick={e => e.stopPropagation()}>
        <div className="confirm-title"><Icon name="warn" /> {f.title || 'Não foi possível abrir a aba'}</div>
        <div className="confirm-msg" style={{ whiteSpace: 'pre-wrap' }}>
          {f.message}
          {f.path ? `\n\nPasta: ${f.path}` : ''}
        </div>
        {f.next_step && (
          <div className="confirm-msg" style={{ borderLeft: '3px solid #f59e0b', paddingLeft: 10, marginTop: 8 }}>
            <b>O que fazer:</b> {f.next_step}
          </div>
        )}
        <div className="confirm-actions" style={{ marginTop: 16 }}>
          <button className="confirm-btn" onClick={close}>Fechar</button>
          <button className="confirm-btn confirm-btn--primary" onClick={goSettings}>
            {folder ? 'Abrir Configurações' : 'Abrir Diagnóstico'}
          </button>
        </div>
      </div>
    </div>
  )
}
