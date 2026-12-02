import React, { useRef, useState } from 'react'
import { haptic } from '../../utils/haptics'
import Icon from '../Icon'

const SWIPE_THRESHOLD = 55   // px mínimos para confirmar o swipe

/**
 * Botões de aprovação/negação de permissão reutilizáveis.
 * Usado em PermissionPanel (ChatScreen) e OverviewScreen.
 *
 * loading   — desabilita ambos os botões e mostra "…" enquanto aguarda resposta
 * Swipe direito → Aprovar | Swipe esquerdo → Negar  (apenas modo não-compact)
 */
export default function PermissionButtons({ permId, permName, permSummary, onAnswer, compact = false, loading = false }) {
  // ── Swipe gesture (modo não-compact) ─────────────────────────────────────
  const swipeStartX = useRef(null)
  const [swipeDelta, setSwipeDelta] = useState(0)   // px de deslocamento atual

  if (!permId) return null

  const answer = v => {
    if (loading) return
    haptic(v ? 12 : [8, 40, 8])
    onAnswer(v)
  }

  function onTouchStart(e) {
    if (loading) return
    swipeStartX.current = e.touches[0].clientX
    setSwipeDelta(0)
  }

  function onTouchMove(e) {
    if (swipeStartX.current === null || loading) return
    const dx = e.touches[0].clientX - swipeStartX.current
    // Limita visualmente para não sair muito da tela
    setSwipeDelta(Math.max(-120, Math.min(120, dx)))
  }

  function onTouchEnd() {
    if (swipeStartX.current === null) return
    const dx = swipeDelta
    swipeStartX.current = null
    setSwipeDelta(0)

    if (dx > SWIPE_THRESHOLD) answer(true)        // swipe direito → APROVAR
    else if (dx < -SWIPE_THRESHOLD) answer(false) // swipe esquerdo → NEGAR
  }

  if (compact) {
    return (
      <div className="ov-perm-row">
        <span className="ov-perm-label">{permName || permSummary || 'Permissão necessária'}</span>
        <div className="ov-perm-btns">
          <button className="ov-perm-allow" onClick={() => answer(true)}  disabled={loading}>
            {loading ? '…' : 'Permitir'}
          </button>
          <button className="ov-perm-deny"  onClick={() => answer(false)} disabled={loading}>
            {loading ? '…' : 'Negar'}
          </button>
        </div>
      </div>
    )
  }

  // Modo completo — com swipe
  const showApproveHint = swipeDelta >  20
  const showDenyHint    = swipeDelta < -20
  const swipeStyle = swipeDelta !== 0
    ? { transform: `translateX(${swipeDelta}px)`, transition: 'none' }
    : { transition: 'transform .2s ease' }

  return (
    <div
      className="perm on"
      onTouchStart={onTouchStart}
      onTouchMove={onTouchMove}
      onTouchEnd={onTouchEnd}
      style={{ overflow: 'hidden' }}
    >
      {/* Hint de swipe direito (aprovar) */}
      <div className="perm-swipe-hint perm-swipe-hint--approve" style={{ opacity: showApproveHint ? Math.min(1, swipeDelta / SWIPE_THRESHOLD) : 0 }}>
        <Icon name="check" /> Aprovar
      </div>
      {/* Hint de swipe esquerdo (negar) */}
      <div className="perm-swipe-hint perm-swipe-hint--deny" style={{ opacity: showDenyHint ? Math.min(1, -swipeDelta / SWIPE_THRESHOLD) : 0 }}>
        <Icon name="fail" /> Negar
      </div>

      {/* Conteúdo que se move com o swipe */}
      <div style={swipeStyle}>
        <div className="q">{'O Claude quer usar: ' + permName}</div>
        <div className="d">{permSummary || ''}</div>
        <div className="d perm-swipe-tip" style={{ fontSize: '11px', opacity: 0.5 }}>
          <Icon name="arrow-left" /> Negar &nbsp;&nbsp; Deslize &nbsp;&nbsp; Aprovar →
        </div>
        <div className="btns">
          <button className="ok" onClick={() => answer(true)}  disabled={loading}>
            {loading ? '…' : <><Icon name="check" />{" APROVAR"}</>}
          </button>
          <button className="no" onClick={() => answer(false)} disabled={loading}>
            {loading ? '…' : <><Icon name="fail" />{" NEGAR"}</>}
          </button>
        </div>
      </div>
    </div>
  )
}
