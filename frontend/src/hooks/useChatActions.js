import { useApp } from '../context/AppContext'
import { api } from '../api'

/**
 * Ações da aba ativa compartilhadas entre a ChatScreen e o menu global unificado
 * (GlobalMenu). Centraliza interromper / limpar / fechar para não duplicar lógica.
 */
export default function useChatActions() {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const activeTab = activeKey ? tabs[activeKey] : null

  function closeTab() {
    if (!activeTab) return
    if (activeTab.busy && !confirm('O Claude ainda está trabalhando. Fechar mesmo assim?')) return
    api('/api/close', { key: activeKey }).catch(() => {})
  }

  function clearChat() {
    if (!activeTab) return
    if (!confirm('Limpar a conversa desta aba? O Claude vai esquecer o histórico deste projeto.')) return
    const updated = { ...activeTab, permId: null, busy: false }
    dispatch({ type: 'UPSERT_TAB', tab: { ...updated, items: [{ type: 'sys', text: '🧹 limpando...' }] } })
    api('/api/clear', { key: activeKey }).catch(() => {})
  }

  function interrupt() {
    if (!activeTab) return
    if (activeTab.permId) {
      dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, permId: null } })
    }
    const it = { type: 'sys', text: '⏹ parando...' }
    dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, items: [...(activeTab.items || []), it] } })
    api('/api/interrupt', { key: activeKey }).catch(() => {})
  }

  return { activeKey, activeTab, closeTab, clearChat, interrupt }
}
