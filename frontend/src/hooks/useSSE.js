import { useEffect, useRef } from 'react'
import { T } from '../api'
import { useApp } from '../context/AppContext'

export default function useSSE() {
  const { dispatch } = useApp()
  const retryDelay = useRef(2000)
  const retryTimer = useRef(null)
  const esRef = useRef(null)

  useEffect(() => {
    let cancelled = false

    function connect() {
      if (cancelled) return
      const es = new EventSource('/api/events?t=' + encodeURIComponent(T))
      esRef.current = es

      es.onopen = () => {
        retryDelay.current = 2000   // reset backoff ao conectar
        dispatch({ type: 'SET_DISCONNECTED', value: false })
      }

      es.onmessage = (e) => {
        const m = JSON.parse(e.data)

        if (m.type === 'hello') {
          dispatch({ type: 'HANDLE_HELLO', m })
          return
        }

        if (m.type === 'port_conflict') {
          dispatch({ type: 'ADD_PORT_CONFLICT', conflict: { key: m.key, ports: m.ports, conflicts: m.conflicts } })
          return
        }

        if (m.type === 'groups') {
          dispatch({ type: 'SYNC_GROUPS', groups: m.groups })
          return
        }

        dispatch({ type: 'HANDLE_EVENT', m })
      }

      es.onerror = () => {
        es.close()
        if (cancelled) return
        dispatch({ type: 'SET_DISCONNECTED', value: true })
        // Retry com backoff exponencial até 30s
        retryTimer.current = setTimeout(() => {
          retryDelay.current = Math.min(retryDelay.current * 2, 30000)
          connect()
        }, retryDelay.current)
      }
    }

    connect()

    return () => {
      cancelled = true
      clearTimeout(retryTimer.current)
      esRef.current?.close()
    }
  }, [dispatch])
}
