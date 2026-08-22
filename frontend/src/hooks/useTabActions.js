import { useApp } from '../context/AppContext'
import { api, T } from '../api'

/**
 * Ações de aba parametrizadas por `key` (qualquer aba, não só a ativa).
 * Fonte única reusada pela TabBar (long-press / context menu), OverviewScreen
 * e useChatActions (que apenas amarra a aba ativa).
 */
export default function useTabActions() {
  const { state, dispatch } = useApp()
  const { tabs } = state

  function flashErr(text) {
    dispatch({ type: 'SET_FLASH', flash: { text, kind: 'err', duration: 4000 } })
  }

  function closeTab(key) {
    const tb = tabs[key]
    if (!tb) return
    if (tb.busy && !confirm('Esta aba está ocupada (Claude trabalhando). Fechar mesmo assim?')) return
    const userMsgs = (tb.items || []).filter(i => i.type === 'user').length
    if (userMsgs > 0 && !confirm(
      `Fechar "${tb.name}"?\n\nEsta conversa tem ${userMsgs} mensagem${userMsgs > 1 ? 's' : ''} — o histórico será perdido.`
    )) return
    api('/api/close', { key }).catch(() => flashErr('Erro ao fechar aba. Tente novamente.'))
  }

  function clearChat(key) {
    const tb = tabs[key]
    if (!tb) return
    if (!confirm('Limpar a conversa desta aba? O Claude vai esquecer o histórico deste projeto.')) return
    dispatch({ type: 'UPSERT_TAB', tab: { ...tb, permId: null, busy: false, items: [{ type: 'sys', text: '🧹 limpando...' }] } })
    api('/api/clear', { key }).catch(() => flashErr('Erro ao limpar conversa. Tente novamente.'))
  }

  function interrupt(key) {
    const tb = tabs[key]
    if (!tb) return
    const base = tb.permId ? { ...tb, permId: null } : tb
    dispatch({ type: 'UPSERT_TAB', tab: { ...base, items: [...(tb.items || []), { type: 'sys', text: '⏹ parando...' }] } })
    api('/api/interrupt', { key }).catch(() => flashErr('Erro ao interromper o Claude. Tente novamente.'))
  }

  function openTerminal(key) {
    dispatch({ type: 'SWITCH_TAB', key })
    dispatch({ type: 'SET_SCREEN', screen: 'terminal' })
  }

  function duplicateTab(key) {
    const tb = tabs[key]
    if (!tb?.path) return
    dispatch({ type: 'SET_OPENING_NEW', value: true })
    api('/api/open', { path: tb.path }).catch(() => {})
  }

  function exportUrl(key) {
    return `/api/export?key=${encodeURIComponent(key)}&t=${encodeURIComponent(T)}`
  }

  return { closeTab, clearChat, interrupt, openTerminal, duplicateTab, exportUrl }
}
