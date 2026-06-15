import React, { useState } from 'react'
import ReactMarkdown from 'react-markdown'

// Componentes customizados para o markdown do Claude
const mdComponents = {
  // Blocos de código com destaque
  code({ node, inline, className, children, ...props }) {
    const code = String(children).replace(/\n$/, '')
    if (inline) {
      return <code className="md-code-inline" {...props}>{code}</code>
    }
    const lang = (className || '').replace('language-', '')
    return (
      <div className="md-codeblock">
        {lang && <div className="md-codeblock-lang">{lang}</div>}
        <pre><code {...props}>{code}</code></pre>
      </div>
    )
  },
  // Links abrem em nova aba
  a({ href, children }) {
    return <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>
  },
  // Parágrafos sem margin-bottom excessiva
  p({ children }) {
    return <p className="md-p">{children}</p>
  },
}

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
          <ReactMarkdown components={mdComponents}>
            {item.text}
          </ReactMarkdown>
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
