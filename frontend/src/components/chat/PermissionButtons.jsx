import React from 'react'
import { haptic } from '../../utils/haptics'

/**
 * Botões de aprovação/negação de permissão reutilizáveis.
 * Usado em PermissionPanel (ChatScreen) e OverviewScreen.
 */
export default function PermissionButtons({ permId, permName, permSummary, onAnswer, compact = false }) {
  if (!permId) return null
  const answer = v => { haptic(v ? 12 : [8, 40, 8]); onAnswer(v) }
  return (
    <div className={compact ? 'ov-perm-row' : 'perm on'}>
      {compact ? (
        <>
          <span className="ov-perm-label">{permName || permSummary || 'Permissão necessária'}</span>
          <div className="ov-perm-btns">
            <button className="ov-perm-allow" onClick={() => answer(true)}>Permitir</button>
            <button className="ov-perm-deny"  onClick={() => answer(false)}>Negar</button>
          </div>
        </>
      ) : (
        <>
          <div className="q">{'O Claude quer usar: ' + permName}</div>
          <div className="d">{permSummary || ''}</div>
          <div className="btns">
            <button className="ok" onClick={() => answer(true)}>✓ APROVAR</button>
            <button className="no" onClick={() => answer(false)}>✗ NEGAR</button>
          </div>
        </>
      )}
    </div>
  )
}
