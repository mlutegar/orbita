import React, { useMemo } from 'react'
import { useApp } from '../context/AppContext'
import { api } from '../api'
import { openProject } from '../utils/openProject'
import useDefaultModel from '../hooks/useDefaultModel'
import TabNameModal from './TabNameModal'
import ProjectRenameModal from './ProjectRenameModal'
import { baseName, buildOpenBody, duplicateName, pickInitialModel } from '../utils/tabName'
import { closeOrigWarnings, loadCloseOrig, saveCloseOrig } from '../utils/bgTasks'
import { useUiActions } from '../context/UiActionsContext'
import useTabActions from '../hooks/useTabActions'

/**
 * Host global do modal de nome para "Duplicar aba" e "Renomear aba".
 * Qualquer tela (barra de abas, lateral, visão geral, sheet do celular) só dispara
 * SET_TAB_NAME_REQUEST; o modal é o mesmo da criação de aba nova.
 */
export default function TabNameHost() {
  const { state, dispatch } = useApp()
  const req = state.tabNameRequest
  const tab = req ? state.tabs[req.key] : null
  const { defaultModel, models } = useDefaultModel()
  const { invoke } = useUiActions()
  const { closeTab } = useTabActions()

  const groups = useMemo(() => (
    (state.tabGroupOrder || []).map(id => state.tabGroups?.[id]).filter(Boolean)
      .map(g => ({ id: g.id, name: g.name || g.id }))
  ), [state.tabGroupOrder, state.tabGroups])

  const preq = state.projectRenameRequest
  if (preq) return <ProjectRenameModal req={preq} onClose={() => dispatch({ type: 'SET_PROJECT_RENAME_REQUEST', value: null })} />
  if (!req || !tab) return null
  const close = () => dispatch({ type: 'SET_TAB_NAME_REQUEST', value: null })

  if (req.mode === 'rename') {
    return (
      <TabNameModal
        key={req.key + ':rename'}
        mode="rename"
        title="Renomear aba"
        projectPath={tab.path}
        initialName={tab.name || ''}
        confirmLabel="Salvar"
        onCancel={close}
        onConfirm={({ name, remember }) => {
          api('/api/rename', { key: req.key, label: name.trim(), remember }).catch(() => {})
          close()
        }}
      />
    )
  }

  // duplicar: mantém grupo, tag, pasta e modelo da aba original como padrão do modal
  const origModel = tab.model || ''
  return (
    <TabNameModal
      key={req.key + ':duplicate'}
      mode="duplicate"
      title="Duplicar aba"
      projectPath={tab.path}
      initialName={duplicateName(tab.name || baseName(tab.path))}
      models={models}
      initialModel={pickInitialModel(origModel, defaultModel, models)}
      defaultModelId={defaultModel}
      groups={groups}
      initialGroupId={state.tabGroupAssign?.[req.key] || ''}
      showTag
      initialTag={state.tabTags?.[req.key] || ''}
      showRemember={false}
      showCloseOrig
      initialCloseOrig={loadCloseOrig(localStorage)}
      confirmLabel="Duplicar"
      onCancel={close}
      onConfirm={async ({ name, model, groupId, tag, closeOrig }) => {
        saveCloseOrig(localStorage, closeOrig)     // lembra a última escolha neste aparelho
        if (closeOrig) {
          // Original ocupada (Claude trabalhando / tarefa em segundo plano): avisa antes de fechar.
          const why = closeOrigWarnings(state.tabs[req.key])
          if (why.length) {
            const ok = await invoke('confirm', {
              title: 'Fechar a aba original?',
              message: `A aba original está ocupada: ${why.join(' e ')}. Fechar interrompe isso (a aba vai para "Fechadas recentemente" e pode ser recuperada). Duplicar e fechar a original mesmo assim?`,
              confirmLabel: 'Duplicar e fechar', danger: true,
            })
            if (!ok) return          // mantém o modal aberto
          }
        }
        close()
        dispatch({ type: 'SET_OPENING_NEW', value: true })
        const opened = await openProject(dispatch, buildOpenBody({
          path: tab.path, name, folderName: baseName(tab.path), model, defaultModel, groupId, tag,
        }))
        if (opened && closeOrig) closeTab(req.key, { skipConfirm: true })   // só fecha se a cópia abriu
      }}
    />
  )
}
