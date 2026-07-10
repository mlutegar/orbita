import { useApp } from '../context/AppContext'
import { haptic } from '../utils/haptics'

/**
 * Lógica de navegação compartilhada entre a bottom-nav (mobile) e a
 * sidebar (desktop). Centraliza ações e a contagem de alertas por aba.
 */
export default function useNav() {
  const { state, dispatch } = useApp()
  const { screen, activeKey, tabs } = state

  // Alertas em abas que NÃO são a ativa: permissão pendente e prontas (unread).
  let pending = 0, done = 0
  for (const [key, tb] of Object.entries(tabs || {})) {
    if (key === activeKey) continue
    if (tb?.permId) pending++
    else if (tb?.unread) done++
  }
  const badge = pending || done

  function goChat() {
    if (!activeKey) return
    haptic()
    dispatch({ type: 'SET_SCREEN', screen: 'chat' })
  }
  function goOverview() {
    haptic()
    dispatch({ type: 'SET_SCREEN', screen: 'overview' })
  }
  function newTab() {
    haptic()
    dispatch({ type: 'SET_OPENING_NEW', value: true })
    dispatch({ type: 'SET_SCREEN', screen: 'picker' })
  }
  function openMenu() {
    haptic()
    dispatch({ type: 'SET_MENU', open: true })
  }

  return { screen, activeKey, pending, done, badge, goChat, goOverview, newTab, openMenu }
}
