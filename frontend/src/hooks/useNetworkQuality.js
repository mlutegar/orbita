import { useEffect, useRef, useState } from 'react'

const PING_INTERVAL_MS  = 15000   // pinga a cada 15s
const SLOW_THRESHOLD_MS = 2000    // considera "lenta" se RTT médio > 2s
const WINDOW_SIZE       = 5       // média móvel dos últimos 5 pings

/**
 * useNetworkQuality()
 *
 * Pinga /api/ping periodicamente e detecta conexão lenta.
 * Retorna { slow: boolean }
 *
 * slow = true quando a média dos últimos 5 RTTs supera SLOW_THRESHOLD_MS
 * e a conexão SSE ainda está ativa (offline já é coberto pelo badge "⚠ offline").
 */
export function useNetworkQuality() {
  const [slow, setSlow]   = useState(false)
  const samples           = useRef([])
  const cancelledRef      = useRef(false)

  useEffect(() => {
    cancelledRef.current = false

    async function ping() {
      if (cancelledRef.current) return
      const t0 = performance.now()
      try {
        const res = await fetch('/api/ping?t=' + encodeURIComponent(
          localStorage.getItem('cw_token') || ''
        ), { signal: AbortSignal.timeout(4000) })
        if (!res.ok) return
        const rtt = performance.now() - t0
        samples.current = [...samples.current.slice(-(WINDOW_SIZE - 1)), rtt]
        const avg = samples.current.reduce((a, b) => a + b, 0) / samples.current.length
        if (!cancelledRef.current) setSlow(avg > SLOW_THRESHOLD_MS)
      } catch {
        // falha de rede — não atualiza (o badge de offline já cobre isso)
      }
    }

    ping()
    const id = setInterval(ping, PING_INTERVAL_MS)
    return () => {
      cancelledRef.current = true
      clearInterval(id)
    }
  }, [])

  return { slow }
}
