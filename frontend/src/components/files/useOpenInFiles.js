import { useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { useUiActions } from '../../context/UiActionsContext'
import { projectLabel } from '../../utils/overview'
import { cleanRel, relativeTo, baseName } from '../../utils/fileKinds'
import { pfGet, pfResolve } from './filesApi'

/** Abre um arquivo (caminho relativo ao projeto da aba, ou absoluto) na aba "Arquivos · projeto".
 *  Se o caminho não pertencer a nenhum projeto liberado, cai no preview antigo (modal). */
export default function useOpenInFiles() {
  const { state, dispatch } = useApp()
  const { invoke } = useUiActions()

  return useCallback(async (tabKey, path, name) => {
    const tab = state.tabs[tabKey]
    let project = tab?.path || ''
    let rel = null
    const abs = /^([A-Za-z]:[\\/]|\/)/.test(path || '')
    if (abs) {
      rel = project ? relativeTo(project, path) : null
      if (rel == null) {
        const r = await pfGet('locate', '', { path })
        if (r.ok) { project = r.data.project; rel = r.data.rel } else project = ''
      }
    } else {
      rel = cleanRel(path)
    }
    if (!project || rel == null) {
      invoke('openFilePreview', path, tabKey || '', name || baseName(path))
      return false
    }
    if (!abs) {
      const res = await pfResolve(project, rel)       // "n3.png" solto → acha a pasta certa
      if (res) rel = res.rel
    }
    const label = tab && project === tab.path ? projectLabel(tab) : baseName(project)
    dispatch({ type: 'FILES_OPEN', project, name: label, rel })
    return true
  }, [state.tabs, dispatch, invoke])
}
