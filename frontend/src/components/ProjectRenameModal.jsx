import React from 'react'
import { api } from '../api'
import TabNameModal from './TabNameModal'

/**
 * "Renomear projeto": muda só o NOME DE EXIBIÇÃO (salvo por caminho no app).
 * A pasta no disco não é tocada. "Restaurar nome original" remove o nome de exibição.
 * Mesmo modal da criação/renomeação de aba (bottom sheet no celular, diálogo no PC).
 */
export default function ProjectRenameModal({ req, onClose, onSaved }) {
  async function save(name) {
    try {
      const r = await api('/api/project/rename', { path: req.path, name })
      if (onSaved) onSaved(r)
    } catch { /* o evento SSE atualiza as abas; falha silenciosa mantém o nome atual */ }
    onClose()
  }
  return (
    <TabNameModal
      key={req.path + ':project'}
      mode="rename"
      title="Renomear projeto"
      inputLabel="Nome do projeto"
      projectPath={req.path}
      initialName={req.renamed ? req.name : ''}
      showRemember={false}
      confirmLabel="Salvar"
      onCancel={onClose}
      onConfirm={({ name }) => save(name.trim())}
      onRestore={req.renamed ? () => save('') : undefined}
    />
  )
}
