import React from 'react'
import { useApp } from '../../context/AppContext'
import Icon from '../Icon'

/**
 * Banner exibido quando o projeto da aba ativa tem portas que conflitam
 * com outro projeto aberto. Oferece um botão para gerar um prompt de correção.
 */
export default function PortConflictBanner() {
  const { state, dispatch } = useApp()
  const { activeKey, tabs, portConflicts } = state

  const conflict = portConflicts.find(c => c.key === activeKey)
  if (!conflict) return null

  const activeTab = tabs[activeKey]
  const projectName = activeTab?.name || 'este projeto'

  function dismiss() {
    dispatch({ type: 'DISMISS_PORT_CONFLICT', key: activeKey })
  }

  function generatePrompt() {
    // Monta um prompt explicativo pedindo ao Claude para resolver o conflito
    const lines = conflict.conflicts.map(c =>
      `• porta ${c.port} → também usada por "${c.other_name}"`
    )
    const prompt =
      `Conflito de porta detectado!\n\n` +
      `As seguintes portas de "${projectName}" já estão em uso por outros projetos abertos:\n` +
      lines.join('\n') +
      `\n\nPor favor:\n` +
      `1. Identifique onde cada porta conflitante está configurada neste projeto (vite.config.*, .env, package.json, settings.py, etc.).\n` +
      `2. Escolha uma porta alternativa livre (+1 ou +10 da atual).\n` +
      `3. Atualize os arquivos de configuração para usar a nova porta.\n` +
      `4. Se o front-end fizer chamadas hardcoded ao back-end, atualize essas referências também.\n` +
      `5. Reporte quais portas foram alteradas e como rodar o projeto agora.`

    dispatch({ type: 'SET_PREFILL', text: prompt })
    dismiss()
  }

  const portList = [...new Set(conflict.conflicts.map(c => c.port))].join(', ')

  return (
    <div className="port-conflict-banner">
      <div className="port-conflict-body">
        <span className="port-conflict-icon"><Icon name="warn" /></span>
        <div className="port-conflict-text">
          <strong>Conflito de porta!</strong>
          <span> Porta{conflict.conflicts.length > 1 ? 's' : ''} <code>{portList}</code> também {conflict.conflicts.length > 1 ? 'estão' : 'está'} em uso por{' '}
            {[...new Set(conflict.conflicts.map(c => c.other_name))].join(', ')}.
          </span>
        </div>
      </div>
      <div className="port-conflict-actions">
        <button className="port-conflict-fix-btn" onClick={generatePrompt}>
          <Icon name="wrench" /> Gerar prompt de correção
        </button>
        <button className="port-conflict-dismiss-btn" onClick={dismiss}><Icon name="x" /></button>
      </div>
    </div>
  )
}
