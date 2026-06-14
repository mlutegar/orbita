import React, { useState } from 'react'

export default function Message({ item }) {
  const [copyState, setCopyState] = useState('📋')

  function copyText() {
    navigator.clipboard.writeText(item.text).then(() => {
      setCopyState('✓')
      setTimeout(() => setCopyState('📋'), 1500)
    }).catch(() => {
      setCopyState('✗')
      setTimeout(() => setCopyState('📋'), 1500)
    })
  }

  switch (item.type) {
    case 'sys':
      return <div className="msg sys">{item.text}</div>
    case 'user':
      return <div className="msg user">{'Você: ' + item.text}</div>
    case 'assistant':
      return (
        <div className="msg claude">
          {item.text}
          <button
            className={'copybtn' + (copyState === '✓' ? ' ok' : '')}
            title="Copiar mensagem"
            onClick={copyText}
          >
            {copyState}
          </button>
        </div>
      )
    case 'tool':
      return <div className="msg tool">{'🔧 ' + item.name + '\n' + (item.summary || '')}</div>
    case 'result_out':
      return <div className="msg out">{item.text}</div>
    case 'error':
      return <div className="msg err">{item.text}</div>
    default:
      return null
  }
}
