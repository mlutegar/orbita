import { useApp } from '../context/AppContext'
import { api, apiFetch, T } from '../api'
import { primeKeyboard } from '../utils/primeKeyboard'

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

  // Fechar NÃO apaga nada (P08): a aba vai para "Fechadas recentemente" e pode ser
  // reaberta com a mesma sessão. Só confirma se estiver ocupada (interrompe a tarefa).
  // skipConfirm: quando quem chama já confirmou na própria UI (ex.: bottom-sheet)
  function closeTab(key, { skipConfirm = false, silent = false, keep = false, force = false } = {}) {
    const tb = tabs[key]
    if (!tb) return
    if (!skipConfirm && tb.busy && !confirm('Esta aba está ocupada (Claude trabalhando). Fechar mesmo assim?')) return
    const name = tb.name || 'aba'
    const post = (f) => api('/api/close', { key, ...(keep ? { keep: true } : {}), ...(f ? { force: true } : {}) })
    return post(force).then(async (res) => {
      if (res.status === 409) {          // P10.1.45: trabalho pendente só fecha com confirmação explícita
        const d = await res.json().catch(() => ({}))
        if (d.code !== 'work_pending' || !confirm(`${d.error} Há trabalho em andamento. Fechar mesmo assim?`)) return false
        res = await post(true)
      }
      if (!res.ok) { if (!silent) flashErr('Não foi possível fechar a aba.'); return false }
      if (silent) return res.ok
      // Aviso rápido com "Desfazer" (~6s)
      dispatch({
        type: 'SET_FLASH',
        flash: {
          text: `Aba "${name.length > 28 ? name.slice(0, 27) + '…' : name}" fechada`, kind: 'info', duration: 6000,
          action: {
            label: 'Desfazer',
            fn: async () => {
              dispatch({ type: 'SET_OPENING_NEW', value: true })
              try {
                const r = await api('/api/closed/reopen', { key }, { timeout: 45000, noRetry: true })
                const d = await r.json().catch(() => ({}))
                if (!r.ok || d.error) throw new Error(d.error || 'falha')
                dispatch({ type: 'SET_SCREEN', screen: 'chat' })
              } catch (e) {
                dispatch({ type: 'SET_OPENING_NEW', value: false })
                flashErr(`Não foi possível desfazer: ${e.message}`)
              }
            },
          },
        },
      })
    }).catch(() => { flashErr('Erro ao fechar aba. Tente novamente.') })
  }

  // Conta mensagens do usuário — usado pela UI para decidir se precisa confirmar
  function tabUserMsgCount(key) {
    const tb = tabs[key]
    if (!tb) return 0
    return (tb.items || []).filter(i => i.type === 'user').length
  }

  function clearChat(key) {
    const tb = tabs[key]
    if (!tb) return
    if (!confirm('Limpar a conversa desta aba? O Claude vai esquecer o histórico deste projeto.')) return
    dispatch({ type: 'UPSERT_TAB', tab: { ...tb, permId: null, busy: false, items: [{ type: 'sys', text: 'limpando...' }] } })
    api('/api/clear', { key }).catch(() => flashErr('Erro ao limpar conversa. Tente novamente.'))
  }

  function interrupt(key, msgId) {
    const tb = tabs[key]
    if (!tb) return
    // P1.2: o pedido vira UMA operação de cancelamento no servidor (cliques repetidos reutilizam a mesma). O painel
    // "ExecHealthPanel" mostra os estados reais e os prazos; não existe mais um "parando..." sem fim.
    // P10.1.17: `msg_id` (quando conhecido) amarra o pedido àquela execução; o servidor ignora se já terminou.
    const base = tb.permId ? { ...tb, permId: null } : tb
    const undo = () => dispatch({ type: 'UPSERT_TAB', tab: { ...base, cancelRequested: false } })
    dispatch({ type: 'UPSERT_TAB', tab: { ...base, cancelRequested: true } })
    const body = msgId ? { key, msg_id: msgId } : { key }
    api('/api/exec/cancel', body, { noRetry: true, timeout: 15000 })
      .then(async r => {
        const d = await r.json().catch(() => ({}))
        if (!r.ok) {
          undo()
          flashErr(d.error || 'Não foi possível pedir o cancelamento. Tente novamente.')
        } else if (!d.cancel) {
          undo()                       // nada em execução / já terminou sozinha: não deixa "cancelando..." preso
        }
      })
      .catch(async () => {
        // Sem resposta (rede/tempo): o pedido pode ter chegado. Confere o estado REAL antes de declarar erro.
        try {
          const h = await (await apiFetch('/api/exec/health?key=' + encodeURIComponent(key), { timeout: 6000 })).json()
          if (h && h.cancel && !h.cancel.terminal) return   // o servidor recebeu: segue o acompanhamento real
          if (h && !h.busy) { undo(); return }              // terminou por conta própria
        } catch { /* sem confirmação: cai no erro */ }
        undo()
        flashErr('Erro ao interromper o Claude. Tente novamente.')
      })
  }

  function openTerminal(key) {
    dispatch({ type: 'SWITCH_TAB', key })
    dispatch({ type: 'SET_SCREEN', screen: 'terminal' })
  }

  // Duplicar e renomear abrem o MESMO modal de nome da criação (TabNameHost, global).
  // primeKeyboard() roda dentro do toque para o teclado do celular abrir já focado.
  function duplicateTab(key) {
    if (!tabs[key]?.path) return
    primeKeyboard()
    dispatch({ type: 'SET_TAB_NAME_REQUEST', value: { mode: 'duplicate', key } })
  }

  function renameTab(key) {
    if (!tabs[key]) return
    primeKeyboard()
    dispatch({ type: 'SET_TAB_NAME_REQUEST', value: { mode: 'rename', key } })
  }

  // Renomear PROJETO (nome de exibição por caminho; a pasta no disco não muda).
  function renameProject(key) {
    const tb = tabs[key]
    if (!tb?.path) return
    primeKeyboard()
    dispatch({ type: 'SET_PROJECT_RENAME_REQUEST', value: {
      path: tb.path, name: tb.projectName || '', folderName: tb.folderName || '', renamed: !!tb.projectRenamed,
    } })
  }

  function exportUrl(key) {
    return `/api/export?key=${encodeURIComponent(key)}&t=${encodeURIComponent(T)}`
  }

  return { closeTab, clearChat, interrupt, openTerminal, duplicateTab, renameTab, renameProject, exportUrl, tabUserMsgCount }
}
