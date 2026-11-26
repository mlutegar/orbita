import { useApp } from '../context/AppContext'
import { api } from '../api'

/**
 * P08 — abas fechadas recuperáveis. A lista vem do servidor (SSE `closed_tabs` +
 * `hello`), então sobrevive a reload e sincroniza entre dispositivos.
 *
 *   reopen(key?)           reabre (a última, se key omitida) retomando a MESMA sessão
 *   deletePermanently(key) exclusão definitiva (pede confirmação)
 */
export function timeAgoShort(ts) {
  if (!ts) return ''
  const diff = Date.now() / 1000 - ts
  if (diff < 60) return 'agora'
  if (diff < 3600) return `há ${Math.floor(diff / 60)} min`
  if (diff < 86400) return `há ${Math.floor(diff / 3600)} h`
  return `há ${Math.floor(diff / 86400)} d`
}

export default function useClosedTabs() {
  const { state, dispatch } = useApp()
  const closedTabs = state.closedTabs || []

  function flash(text, kind = 'ok', duration = 3500) {
    dispatch({ type: 'SET_FLASH', flash: { text, kind, duration } })
  }

  async function reopen(key) {
    if (!key && closedTabs.length === 0) {
      flash('Nenhuma aba fechada para reabrir', 'info')
      return { ok: false }
    }
    // openingNew faz o 'load' do servidor ativar a aba reaberta e ir para o chat.
    dispatch({ type: 'SET_OPENING_NEW', value: true })
    try {
      const r = await api('/api/closed/reopen', key ? { key } : {}, { timeout: 45000, noRetry: true })
      const d = await r.json().catch(() => ({}))
      if (!r.ok || d.error) {
        dispatch({ type: 'SET_OPENING_NEW', value: false })
        flash(`❌ ${d.error || 'Não foi possível reabrir a aba'}`, 'err', 5000)
        return { ok: false }
      }
      if (d.already_open) {
        dispatch({ type: 'SET_OPENING_NEW', value: false })
        dispatch({ type: 'SWITCH_TAB', key: d.key })
      }
      dispatch({ type: 'SET_SCREEN', screen: 'chat' })
      flash(d.group_fallback
        ? `Aba reaberta em "Sem grupo" (o grupo original não existe mais)`
        : `✓ Aba reaberta${d.name ? `: ${d.name}` : ''}`, d.group_fallback ? 'info' : 'ok', d.group_fallback ? 5000 : 3000)
      return { ok: true, ...d }
    } catch {
      dispatch({ type: 'SET_OPENING_NEW', value: false })
      flash('❌ Erro de conexão ao reabrir a aba', 'err', 5000)
      return { ok: false }
    }
  }

  async function deletePermanently(key, name) {
    if (!window.confirm(
      `Excluir definitivamente "${name || 'esta aba'}"?\n\nA conversa e o histórico serão apagados e NÃO poderão ser recuperados.`
    )) return false
    try {
      const r = await api('/api/closed/delete', { key }, { noRetry: true })
      const d = await r.json().catch(() => ({}))
      if (!r.ok || d.error) { flash(`❌ ${d.error || 'Não foi possível excluir'}`, 'err', 5000); return false }
      flash('Aba excluída definitivamente', 'info')
      return true
    } catch {
      flash('❌ Erro de conexão ao excluir', 'err', 5000)
      return false
    }
  }

  return { closedTabs, reopen, deletePermanently }
}
