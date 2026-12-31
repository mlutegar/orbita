import { useApp } from '../context/AppContext'
import { useUiActions } from '../context/UiActionsContext'
import { api } from '../api'

/** P10.1.48: "Não esperar esta tarefa" — confirma e avisa o servidor. O processo não é encerrado. */
export default function useIgnoreBgTask() {
  const { dispatch } = useApp()
  const { invoke } = useUiActions()
  return async (key, task) => {
    const ok = await invoke('confirm', {
      title: 'Não esperar esta tarefa?',
      message: `A execução deixa de esperar “${task.description || task.command || 'tarefa'}” e conclui com a última resposta. O processo continua rodando.`,
      confirmLabel: 'Não esperar',
    })
    if (!ok) return
    try {
      const r = await api('/api/bg_tasks/ignore', { key, id: task.id }, { noRetry: true, timeout: 15000 })
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || 'falhou')
    } catch (e) {
      dispatch({ type: 'SET_FLASH', flash: { text: `Não foi possível deixar de esperar a tarefa: ${e.message}`, kind: 'err', duration: 5000 } })
    }
  }
}
