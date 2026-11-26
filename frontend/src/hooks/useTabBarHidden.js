/**
 * Retorna `true` quando a barra de abas de cima deve ficar OCULTA,
 * considerando o modo escolhido (`state.tabBarMode`) e a largura da viewport.
 *   - 'hidden' → sempre oculta
 *   - 'mobile' → oculta só no celular (<900px)
 *   - 'shown'  → sempre visível
 */
import { useApp } from '../context/AppContext'
import useIsMobile from './useIsMobile'

export default function useTabBarHidden() {
  const { state } = useApp()
  const isMobile = useIsMobile()
  const mode = state.tabBarMode || 'hidden'
  if (mode === 'shown') return false
  if (mode === 'mobile') return isMobile
  return true  // 'hidden'
}
