import { useEffect } from 'react'
import { useApp } from '../context/AppContext'

/**
 * Atalhos de teclado (desktop):
 *   Ctrl/Cmd+B      → colapsar/expandir a sidebar
 *   Ctrl/Cmd+T      → nova aba
 *   Ctrl/Cmd+1..9   → trocar para a N-ésima aba
 */
export default function useKeyboardShortcuts() {
  const { state, dispatch } = useApp()

  useEffect(() => {
    function onKey(e) {
      const mod = e.ctrlKey || e.metaKey
      if (!mod) return
      const k = e.key.toLowerCase()

      if (k === 'b') {
        e.preventDefault()
        dispatch({ type: 'SET_SIDEBAR' })
        return
      }
      if (k === 't') {
        e.preventDefault()
        dispatch({ type: 'SET_OPENING_NEW', value: true })
        dispatch({ type: 'SET_SCREEN', screen: 'picker' })
        return
      }
      if (k >= '1' && k <= '9') {
        const idx = Number(k) - 1
        const key = state.tabOrder[idx]
        if (key) {
          e.preventDefault()
          dispatch({ type: 'SWITCH_TAB', key })
        }
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [state.tabOrder]) // eslint-disable-line react-hooks/exhaustive-deps
}
