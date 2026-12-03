import { useEffect, useRef } from 'react'

/**
 * useBusyNotification(busy, tabName)
 *
 * Mostra uma notificação nativa do browser quando o Claude termina de responder
 * e o usuário está com a aba em segundo plano (tela escura, outra app, etc.).
 *
 * Pede permissão na primeira vez que `busy` fica true (momento de maior contexto:
 * o usuário acabou de mandar uma mensagem e provavelmente vai aguardar).
 *
 * Compatível com Chrome, Safari 16.4+ (PWA instalada) e Firefox.
 */
export function useBusyNotification(busy, tabName) {
  const prevBusyRef       = useRef(false)
  const permAskedRef      = useRef(false)

  // Pede permissão na primeira vez que Claude fica ocupado
  useEffect(() => {
    if (!busy || permAskedRef.current) return
    if (!('Notification' in window)) return
    if (Notification.permission === 'default') {
      permAskedRef.current = true
      Notification.requestPermission().catch(() => {})
    }
  }, [busy])

  // Dispara notificação quando busy vai de true → false e usuário não está vendo
  useEffect(() => {
    const wasBusy = prevBusyRef.current
    prevBusyRef.current = busy

    if (!wasBusy || busy) return                            // não é fim de tarefa
    if (document.visibilityState === 'visible') return     // usuário já está vendo
    if (!('Notification' in window)) return
    if (Notification.permission !== 'granted') return

    const name = tabName || 'Claude'
    try {
      const n = new Notification('Órbita', {
        body: `Claude terminou · ${name}`,
        icon: '/icon-192.png',
        tag:  'claude-done',   // substitui notificação anterior (evita spam)
        renotify: false,
      })
      // Clique na notificação foca a janela
      n.onclick = () => { window.focus(); n.close() }
    } catch {
      // Safari pode bloquear; silencioso
    }
  }, [busy, tabName])
}
