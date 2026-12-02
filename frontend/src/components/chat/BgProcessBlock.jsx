import React from 'react'
import Icon from '../Icon'

/**
 * Bloco visual que aparece no chat quando Claude lança um processo em background (Bash com &).
 * Fica pulsando enquanto o processo está rodando e muda para ✓ quando Claude responde de novo.
 */
export default function BgProcessBlock({ item }) {
  const { resolved, cmd } = item
  return (
    <div className={`bg-process-block ${resolved ? 'resolved' : 'running'}`}>
      <div className="bg-process-header">
        {resolved
          ? <span className="bg-process-icon"><Icon name="check" /></span>
          : <span className="bg-process-spinner" />
        }
        <span className="bg-process-label">
          {resolved ? 'Processo concluído' : 'Processo em background rodando…'}
        </span>
      </div>
      {cmd && (
        <code className="bg-process-cmd">{cmd}</code>
      )}
    </div>
  )
}
