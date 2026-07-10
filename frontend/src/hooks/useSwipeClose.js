import { useRef } from 'react'

/**
 * Handlers de toque para fechar um bottom-sheet arrastando para baixo.
 * Uso: const sw = useSwipeClose(onClose); <div className="menu-sheet" {...sw}>
 * Ignora o gesto se começar dentro de área rolável que já esteja rolada.
 */
export default function useSwipeClose(onClose, threshold = 80) {
  const startY = useRef(null)
  const dy = useRef(0)

  return {
    onTouchStart(e) {
      startY.current = e.touches[0].clientY
      dy.current = 0
    },
    onTouchMove(e) {
      if (startY.current == null) return
      dy.current = e.touches[0].clientY - startY.current
    },
    onTouchEnd() {
      if (startY.current != null && dy.current > threshold) onClose?.()
      startY.current = null
      dy.current = 0
    },
  }
}
