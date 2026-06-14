import { useEffect } from 'react'
import { T } from '../api'
import { useApp } from '../context/AppContext'

export default function useSSE() {
  const { dispatch } = useApp()

  useEffect(() => {
    const es = new EventSource('/api/events?t=' + encodeURIComponent(T))

    es.onmessage = (e) => {
      const m = JSON.parse(e.data)

      if (m.type === 'hello') {
        dispatch({ type: 'HANDLE_HELLO', m })
        return
      }

      dispatch({ type: 'HANDLE_EVENT', m })
    }

    es.onerror = () => {
      // EventSource reconecta sozinho
    }

    return () => {
      es.close()
    }
  }, [dispatch])
}
