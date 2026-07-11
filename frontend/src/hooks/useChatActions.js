import { useApp } from '../context/AppContext'
import useTabActions from './useTabActions'

/**
 * Ações da aba ATIVA — fina camada sobre useTabActions (que opera por key).
 * Mantida para a ChatScreen e o GlobalMenu não precisarem passar a key.
 */
export default function useChatActions() {
  const { state } = useApp()
  const { activeKey, tabs } = state
  const activeTab = activeKey ? tabs[activeKey] : null
  const t = useTabActions()

  return {
    activeKey,
    activeTab,
    closeTab: () => activeKey && t.closeTab(activeKey),
    clearChat: () => activeKey && t.clearChat(activeKey),
    interrupt: () => activeKey && t.interrupt(activeKey),
  }
}
