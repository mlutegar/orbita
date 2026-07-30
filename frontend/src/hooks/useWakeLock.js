import { useEffect, useRef } from 'react'

/**
 * useWakeLock(active)
 *
 * Mantém a tela acesa enquanto `active` for true.
 * Usa a Wake Lock API (suportada no Chrome/Safari moderno).
 * Reativa automaticamente se a tela apagou (ex.: tab voltou ao foreground).
 */
export function useWakeLock(active) {
  const lockRef = useRef(null)

  async function acquire() {
    if (!('wakeLock' in navigator)) return
    try {
      lockRef.current = await navigator.wakeLock.request('screen')
    } catch {
      // Permissão negada ou não suportado — silencioso
    }
  }

  function release() {
    lockRef.current?.release().catch(() => {})
    lockRef.current = null
  }

  useEffect(() => {
    if (active) {
      acquire()
    } else {
      release()
    }
    return release
  }, [active])

  // Reativa quando a aba volta para o foreground (a tela pode ter apagado)
  useEffect(() => {
    function onVisibilityChange() {
      if (document.visibilityState === 'visible' && active) acquire()
    }
    document.addEventListener('visibilitychange', onVisibilityChange)
    return () => document.removeEventListener('visibilitychange', onVisibilityChange)
  }, [active])
}
