import React, { useState, forwardRef, memo, lazy, Suspense } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { useApp } from '../../context/AppContext'
import { useUiActions } from '../../context/UiActionsContext'
import { T } from '../../api'

// Carregado sob demanda: a lib de syntax highlighting é o maior peso do bundle.
const Highlighter = lazy(() => import('./Highlighter'))

// ── Bloco de código com syntax highlighting e botão de cópia ────────────────
function CodeBlock({ lang, code }) {
  const { state } = useApp()
  const [copied, setCopied] = useState(false)
  const isDark = state.theme === 'dark'

  function copyCode() {
    navigator.clipboard.writeText(code).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    }).catch(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    })
  }

  return (
    <div className="md-codeblock">
      <div className="md-codeblock-header">
        {lang && <span className="md-codeblock-lang">{lang}</span>}
        <button
          className={'md-codeblock-copy' + (copied ? ' ok' : '')}
          onClick={copyCode}
          title="Copiar código"
        >
          {copied ? '✓' : '📋'}
        </button>
      </div>
      {lang ? (
        <Suspense fallback={<pre style={{ padding: '10px 12px', margin: 0 }}><code>{code}</code></pre>}>
          <Highlighter
            dark={isDark}
            language={lang}
            PreTag="div"
            customStyle={{ margin: 0, padding: '10px 12px', borderRadius: '0 0 6px 6px', fontSize: '13px' }}
            codeTagProps={{ style: { fontFamily: 'monospace' } }}
          >
            {code}
          </Highlighter>
        </Suspense>
      ) : (
        <pre style={{ padding: '10px 12px', margin: 0 }}><code>{code}</code></pre>
      )}
    </div>
  )
}

// ── Componentes customizados para o markdown do Claude ──────────────────────
const mdComponents = {
  // react-markdown v10 removeu o prop `inline`. Código inline chega como <code>
  // (sem <pre> ao redor); blocos cercados chegam como <pre><code>. Por isso
  // separamos: `code` = sempre inline; `pre` = bloco (CodeBlock).
  code({ node, className, children, ...props }) {
    return <code className="md-code-inline" {...props}>{String(children).replace(/\n$/, '')}</code>
  },
  pre({ children }) {
    const codeEl = Array.isArray(children) ? children[0] : children
    const cls = codeEl?.props?.className || ''
    const lang = cls.replace('language-', '')
    const code = String(codeEl?.props?.children ?? '').replace(/\n$/, '')
    return <CodeBlock lang={lang} code={code} />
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

// ── Botões de ação para arquivos (download + preview) ────────────────────────
function FileActions({ filePath, tabKey, toolName }) {
  const { invoke } = useUiActions()
  if (!filePath || !tabKey) return null
  const fileName = filePath.replace(/\\/g, '/').split('/').pop()
  const downloadUrl = `/api/download?key=${encodeURIComponent(tabKey)}&path=${encodeURIComponent(filePath)}&t=${encodeURIComponent(T)}`
  const isEdit = toolName === 'Edit' || toolName === 'MultiEdit' || toolName === 'str_replace_editor'
  const icon = isEdit ? '✏️' : '📄'

  return (
    <span className="file-actions">
      <span className="file-action-name">{icon} {fileName}</span>
      <button
        className="file-action-btn preview-btn"
        onClick={() => invoke('openFilePreview', filePath, tabKey, fileName)}
        title="Visualizar arquivo"
      >
        👁
      </button>
      <a
        href={downloadUrl}
        download={fileName}
        className="file-action-btn download-btn"
        title="Baixar arquivo"
      >
        ⬇
      </a>
    </span>
  )
}

const Message = forwardRef(function Message({ item, tabKey }, ref) {
  const [copyState, setCopyState] = useState('📋')
  const [expanded, setExpanded] = useState(false)
  const { dispatch } = useApp()

  function copyText() {
    navigator.clipboard.writeText(item.text).then(() => {
      setCopyState('✓')
      setTimeout(() => setCopyState('📋'), 1500)
    }).catch(() => {
      setCopyState('✗')
      setTimeout(() => setCopyState('📋'), 1500)
    })
  }

  function editAndResend() {
    dispatch({ type: 'SET_PREFILL', text: item.text })
  }

  switch (item.type) {
    case 'sys':
      return <div ref={ref} className="msg sys">{item.text}</div>

    case 'user':
      return (
        <div ref={ref} className="msg user">
          {'Você: ' + item.text}
          <button
            className="edit-resend-btn"
            onClick={editAndResend}
            title="Editar e reenviar"
          >✏️</button>
        </div>
      )

    case 'assistant':
      return (
        <div ref={ref} className="msg claude">
          <ReactMarkdown remarkPlugins={[remarkGfm]} components={mdComponents}>
            {item.text}
          </ReactMarkdown>
          <button
            className={'copybtn' + (copyState === '✓' ? ' ok' : '')}
            title="Copiar mensagem inteira"
            onClick={copyText}
          >
            {copyState}
          </button>
        </div>
      )

    case 'tool': {
      const hasDiff = Array.isArray(item.diff) && item.diff.length > 0
      return (
        <div ref={ref} className="msg tool">
          <span>{'🔧 ' + item.name + '\n' + (item.summary || '')}</span>
          <FileActions filePath={item.file_path} tabKey={tabKey} toolName={item.name} />
          {hasDiff && (
            <>
              <button className="expand-btn" onClick={() => setExpanded(e => !e)}>
                {expanded ? '▲ ocultar alterações' : '▼ ver alterações'}
              </button>
              {expanded && (
                <pre className="tool-diff">
                  {item.diff.map((ln, i) => {
                    const cls = ln.startsWith('+') ? 'diff-add'
                      : ln.startsWith('-') ? 'diff-del'
                      : ln.startsWith('@@') ? 'diff-hunk' : 'diff-ctx'
                    return <div key={i} className={cls}>{ln || ' '}</div>
                  })}
                </pre>
              )}
            </>
          )}
        </div>
      )
    }

    case 'result_out': {
      const LIMIT = 600
      const full = item.text || ''
      const needsExpand = full.length > LIMIT && !expanded
      const display = needsExpand ? full.slice(0, LIMIT) + ' …' : full
      return (
        <div ref={ref} className="msg out">
          {display}
          {full.length > LIMIT && (
            <button
              className="expand-btn"
              onClick={() => setExpanded(e => !e)}
            >
              {expanded ? '▲ recolher' : '▼ ver tudo'}
            </button>
          )}
        </div>
      )
    }

    case 'error':
      return <div ref={ref} className="msg err">{item.text}</div>

    default:
      return null
  }
})

export default memo(Message)
