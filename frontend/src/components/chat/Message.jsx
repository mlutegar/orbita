import React, { useState, useRef, forwardRef, memo, lazy, Suspense } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { useApp, MSG_TYPE } from '../../context/AppContext'
import { useUiActions } from '../../context/UiActionsContext'
import { T, apiFetch } from '../../api'
import { copyToClipboard } from '../../utils/clipboard'

// Carregado sob demanda: a lib de syntax highlighting é o maior peso do bundle.
const Highlighter = lazy(() => import('./Highlighter'))

// ── Bloco de código com syntax highlighting e botão de cópia ────────────────
function CodeBlock({ lang, code }) {
  const { state, dispatch } = useApp()
  const [copied, setCopied] = useState(false)
  const isDark = state.theme === 'dark'

  async function copyCode() {
    const ok = await copyToClipboard(code)
    setCopied(ok)
    setTimeout(() => setCopied(false), 1500)
    dispatch({ type: 'SET_FLASH', flash: { text: ok ? 'Código copiado ✓' : 'Falha ao copiar', kind: ok ? 'ok' : 'err' } })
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
const IMAGE_EXT = /\.(png|jpg|jpeg|gif|webp|bmp|svg)$/i

function FileActions({ filePath, tabKey, toolName }) {
  const { invoke } = useUiActions()
  const [imgExpanded, setImgExpanded] = useState(false)
  const [sharing, setSharing]         = useState(false)
  if (!filePath || !tabKey) return null
  const fileName = filePath.replace(/\\/g, '/').split('/').pop()
  const downloadUrl = `/api/download?key=${encodeURIComponent(tabKey)}&path=${encodeURIComponent(filePath)}&t=${encodeURIComponent(T)}`
  const isEdit = toolName === 'Edit' || toolName === 'MultiEdit' || toolName === 'str_replace_editor'
  const isImage = IMAGE_EXT.test(fileName)
  const icon = isEdit ? '✏️' : isImage ? '🖼️' : '📄'

  function openVSCode() {
    apiFetch(`/api/open_vscode?key=${encodeURIComponent(tabKey)}&path=${encodeURIComponent(filePath)}`)
  }

  // Força download via blob (evita o browser abrir o arquivo inline)
  async function forceDownload() {
    try {
      const res = await fetch(downloadUrl)
      const blob = await res.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = fileName
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      setTimeout(() => URL.revokeObjectURL(url), 5000)
    } catch {
      // fallback: link direto
      const a = document.createElement('a')
      a.href = downloadUrl
      a.download = fileName
      a.click()
    }
  }

  // Compartilha via Web Share API ou baixa com dica
  async function share() {
    setSharing(true)
    try {
      const res = await fetch(downloadUrl)
      const blob = await res.blob()
      const file = new File([blob], fileName, { type: blob.type || 'application/octet-stream' })
      if (navigator.share && navigator.canShare && navigator.canShare({ files: [file] })) {
        await navigator.share({ files: [file], title: fileName })
      } else if (navigator.share) {
        await navigator.share({ title: fileName, text: fileName })
      } else {
        // HTTP sem Web Share API: baixa e orienta
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url; a.download = fileName
        document.body.appendChild(a); a.click(); document.body.removeChild(a)
        setTimeout(() => URL.revokeObjectURL(url), 5000)
        alert('Arquivo baixado! Abra o app Arquivos/Downloads e compartilhe para o WhatsApp 📂')
      }
    } catch (e) {
      if (e.name !== 'AbortError') console.error('share error', e)
    } finally {
      setSharing(false)
    }
  }

  return (
    <span className="file-actions">
      <span className="file-action-name">{icon} {fileName}</span>
      {isImage && (
        <button
          className="file-action-btn preview-btn"
          onClick={() => setImgExpanded(e => !e)}
          title={imgExpanded ? 'Ocultar imagem' : 'Ver imagem'}
        >
          {imgExpanded ? '🔼' : '🖼'}
        </button>
      )}
      <button
        className="file-action-btn preview-btn"
        onClick={() => invoke('openFilePreview', filePath, tabKey, fileName)}
        title="Visualizar arquivo"
      >
        👁
      </button>
      <button
        className="file-action-btn download-btn"
        onClick={forceDownload}
        title="Baixar arquivo"
      >
        ⬇
      </button>
      <button
        className="file-action-btn"
        onClick={share}
        disabled={sharing}
        title="Compartilhar (WhatsApp, Drive…)"
        style={{ opacity: sharing ? 0.5 : 1 }}
      >
        {sharing ? '⏳' : '↗'}
      </button>
      <button
        className="file-action-btn vscode-btn"
        onClick={openVSCode}
        title="Abrir no VS Code"
      >
        ⎈
      </button>
      {isImage && imgExpanded && (
        <div className="file-inline-img-wrap">
          <img
            src={downloadUrl}
            alt={fileName}
            className="file-inline-img"
            onClick={() => invoke('openFilePreview', filePath, tabKey, fileName)}
          />
        </div>
      )}
    </span>
  )
}

// ── Detecta caminhos de arquivo mencionados em texto livre ───────────────────
const KNOWN_EXT = 'pdf|docx|xlsx|xls|pptx|png|jpg|jpeg|gif|webp|csv|zip|txt|md'
const FULL_PATH_RE = new RegExp(
  `((?:[\\w\\-\\.]+\\/)+[\\w\\-\\. ]+\\.(?:${KNOWN_EXT}))`,
  'gi'
)
const FILE_NAME_RE = new RegExp(
  `([\\w\\-\\. ]+\\.(?:${KNOWN_EXT}))\\s*$`
)
const DIR_CONTEXT_RE = /(?:em\s+)?((?:[\w-.]+\/)+)\s*:?\s*$/

function extractMentionedFiles(text) {
  if (!text) return []
  const seen = new Set()
  const results = []

  // Regex 1: caminhos completos com barra no texto (ex: docs/cronogramas/rel.pdf)
  let m
  FULL_PATH_RE.lastIndex = 0
  while ((m = FULL_PATH_RE.exec(text)) !== null) {
    const p = m[1].trim()
    if (!seen.has(p)) { seen.add(p); results.push(p) }
  }

  // Regex 2: contexto de diretório + nome de arquivo em linhas subsequentes
  const lines = text.split('\n')
  let dirContext = null
  for (const line of lines) {
    const dirMatch = line.match(DIR_CONTEXT_RE)
    if (dirMatch) { dirContext = dirMatch[1]; continue }
    const fileMatch = line.match(FILE_NAME_RE)
    if (fileMatch) {
      const name = fileMatch[1].trim()
      const fullPath = dirContext ? dirContext + name : name
      // só adiciona bare filename (sem slash) se tiver contexto de dir
      if (!seen.has(fullPath) && (fullPath.includes('/') || dirContext)) {
        seen.add(fullPath)
        results.push(fullPath)
      }
    }
  }

  return results
}

const Message = forwardRef(function Message({ item, tabKey }, ref) {
  const [copyState, setCopyState] = useState('📋')
  const [expanded, setExpanded] = useState(false)
  const [longPressMenu, setLongPressMenu] = useState(false)
  const longPressTimer = useRef(null)
  const touchStartY = useRef(null)
  const { dispatch } = useApp()

  async function copyText() {
    const ok = await copyToClipboard(item.text)
    setCopyState(ok ? '✓' : '✗')
    setTimeout(() => setCopyState('📋'), 1500)
    dispatch({ type: 'SET_FLASH', flash: { text: ok ? 'Mensagem copiada ✓' : 'Falha ao copiar', kind: ok ? 'ok' : 'err' } })
  }

  function editAndResend() {
    // TODO: restaurar anexos junto com o texto — as mensagens do tipo 'user'
    // não armazenam os paths dos arquivos anexados (são enviados ao servidor e
    // não ficam no estado cliente). Para implementar: o backend precisaria
    // devolver os file_paths na mensagem 'user', e aqui dispatcharia também
    // { type: 'ADD_STAGED_FILE', file: ... } para cada arquivo.
    dispatch({ type: 'SET_PREFILL', text: item.text })
  }

  // ── Long-press para menu de ações rápidas (#6) ───────────────────────────
  function onMsgTouchStart(e) {
    touchStartY.current = e.touches[0]?.clientY ?? null
    longPressTimer.current = setTimeout(() => {
      // Se o usuário já começou a selecionar texto nativamente, não interrompe
      const sel = window.getSelection()
      if (sel && sel.rangeCount > 0 && !sel.isCollapsed) return
      setLongPressMenu(true)
    }, 750) // 750ms dá tempo ao iOS iniciar seleção nativa antes do menu
  }
  function onMsgTouchEnd() {
    clearTimeout(longPressTimer.current)
    touchStartY.current = null
  }
  function onMsgTouchMove(e) {
    // Cancela apenas se arrastar >10px (evita cancelar por pequeno tremor ao segurar)
    const y = e.touches[0]?.clientY
    if (touchStartY.current !== null && y !== undefined) {
      if (Math.abs(y - touchStartY.current) > 10) {
        clearTimeout(longPressTimer.current)
        touchStartY.current = null
      }
    }
  }

  function LongPressMenu() {
    if (!longPressMenu) return null
    return (
      <div className="lp-overlay" onClick={() => setLongPressMenu(false)}>
        <div className="lp-menu" onClick={e => e.stopPropagation()}>
          <button className="lp-item" onClick={async () => { await copyText(); setLongPressMenu(false) }}>
            📋 Copiar
          </button>
          {item.text && (
            <button className="lp-item" onClick={() => { editAndResend(); setLongPressMenu(false) }}>
              ↩ Usar como prompt
            </button>
          )}
          {item.text && (
            <button className="lp-item" onClick={() => {
              try {
                const favs = JSON.parse(localStorage.getItem('prompt_favorites') || '[]')
                const exists = favs.some(f => f.text === item.text)
                if (!exists) {
                  favs.unshift({ text: item.text, ts: Math.floor(Date.now() / 1000) })
                  localStorage.setItem('prompt_favorites', JSON.stringify(favs))
                  dispatch({ type: 'SET_FLASH', flash: { text: '⭐ Salvo nos favoritos', kind: 'ok' } })
                } else {
                  dispatch({ type: 'SET_FLASH', flash: { text: 'Já está nos favoritos', kind: 'ok' } })
                }
              } catch {}
              setLongPressMenu(false)
            }}>
              ⭐ Salvar nos favoritos
            </button>
          )}
          <button className="lp-item lp-cancel" onClick={() => setLongPressMenu(false)}>
            ✕ Cancelar
          </button>
        </div>
      </div>
    )
  }

  switch (item.type) {
    case MSG_TYPE.SYS:
      return <div ref={ref} className="msg sys">{item.text}</div>

    case MSG_TYPE.USER:
      return (
        <div ref={ref} className="msg user"
          onTouchStart={onMsgTouchStart} onTouchEnd={onMsgTouchEnd} onTouchMove={onMsgTouchMove}
        >
          {'Você: ' + item.text}
          <button
            className="edit-resend-btn"
            onClick={editAndResend}
            title="Editar e reenviar"
          >✏️</button>
          <LongPressMenu />
        </div>
      )

    case MSG_TYPE.ASSISTANT: {
      const mentionedFiles = extractMentionedFiles(item.text)
      const COLLAPSE_LIMIT = 1200   // chars — mensagens maiores ganham botão "ver menos"
      const isLong = (item.text || '').length > COLLAPSE_LIMIT
      // `expanded` reutiliza o estado já declarado no componente
      const showFull = !isLong || expanded
      return (
        <div ref={ref} className="msg claude"
          onTouchStart={onMsgTouchStart} onTouchEnd={onMsgTouchEnd} onTouchMove={onMsgTouchMove}
        >
          <ReactMarkdown remarkPlugins={[remarkGfm]} components={mdComponents}>
            {showFull ? item.text : item.text.slice(0, COLLAPSE_LIMIT)}
          </ReactMarkdown>
          {isLong && (
            <button className="expand-btn" onClick={() => setExpanded(e => !e)}>
              {expanded ? '▲ recolher' : '▼ ver resposta completa'}
            </button>
          )}
          {mentionedFiles.length > 0 && (
            <div className="msg-mentioned-files">
              <span className="msg-mentioned-files-label">📁 Arquivos gerados:</span>
              {mentionedFiles.map(path => (
                <FileActions key={path} filePath={path} tabKey={tabKey} toolName="Write" />
              ))}
            </div>
          )}
          <button
            className={'copybtn' + (copyState === '✓' ? ' ok' : '')}
            title="Copiar mensagem inteira"
            onClick={copyText}
          >
            {copyState}
          </button>
          <LongPressMenu />
        </div>
      )
    }

    case MSG_TYPE.TOOL: {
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

    case MSG_TYPE.ERROR:
      return <div ref={ref} className="msg err">{item.text}</div>

    default:
      return null
  }
})

export default memo(Message)
