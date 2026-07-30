import { useState, useCallback, useRef } from 'react'
import { api } from '../api'

/**
 * useApiAction(path, defaultBody?, opts?)
 *
 * Hook para chamadas de ação (POST) com estado de loading/error automático.
 * Cancela a requisição se o componente desmontar.
 *
 * Retorna: { run, loading, error, reset }
 *   run(overrideBody?)  — dispara a chamada; retorna a Response ou lança erro
 *   loading             — true enquanto a requisição está em voo
 *   error               — string com mensagem de erro, ou null
 *   reset()             — limpa o erro manualmente
 */
export function useApiAction(path, defaultBody, opts = {}) {
  const [loading, setLoading] = useState(false)
  const [error, setError]     = useState(null)
  const acRef                 = useRef(null)

  const reset = useCallback(() => setError(null), [])

  const run = useCallback(async (overrideBody) => {
    if (loading) return

    setLoading(true)
    setError(null)

    const ac = new AbortController()
    acRef.current = ac

    try {
      const body = overrideBody !== undefined ? overrideBody : defaultBody
      const res  = await api(path, body, { ...opts, signal: ac.signal })

      if (!res.ok) {
        const j = await res.json().catch(() => ({}))
        throw new Error(j.error || `HTTP ${res.status}`)
      }

      return res
    } catch (err) {
      if (!ac.signal.aborted) {
        const msg = err?.name === 'AbortError'
          ? 'Tempo esgotado — verifique sua conexão'
          : (err.message || 'Erro de rede')
        setError(msg)
        opts.onError?.(err)
      }
      throw err
    } finally {
      if (!ac.signal.aborted) setLoading(false)
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, loading])

  // Cancela se o componente desmontar com requisição em voo
  const cancel = useCallback(() => acRef.current?.abort(), [])

  return { run, loading, error, reset, cancel }
}
