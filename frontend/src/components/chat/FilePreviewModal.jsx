import React, { useState, useEffect, useCallback, lazy, Suspense } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { useApp } from '../../context/AppContext'
import { useUiActions } from '../../context/UiActionsContext'
import { T } from '../../api'
import { copyToClipboard } from '../../utils/clipboard'
import Icon from '../Icon'

const Highlighter = lazy(() => import('./Highlighter'))

const CODE_EXTS = new Set(['js','jsx','ts','tsx','py','json','html','css','md','txt','sh','bat','yaml','yml','toml','ini','env','csv','xml','java','c','cpp','h','rs','go','rb','php'])
const IMAGE_EXTS = new Set(['png','jpg','jpeg','gif','webp','bmp','svg'])

// Converte [[Página]] e [[Página|alias]] do Obsidian em links markdown (wiki:Página)
function convertWikiLinks(md) {
  if (!md) return md
  return md.replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, (_, target, alias) => {
    const label = (alias || target).trim()
    return `[${label}](wiki:${encodeURIComponent(target.trim())})`
  })
}

export default function FilePreviewModal() {
  const { state } = useApp()
  const { register } = useUiActions()
  const [open, setOpen] = useState(false)
  const [filePath, setFilePath] = useState('')
  const [tabKey, setTabKey] = useState('')
  const [fileName, setFileName] = useState('')
  const [content, setContent] = useState('')
  const [fmt, setFmt] = useState('text')        // 'markdown' | 'text'
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [extracted, setExtracted] = useState(false)
  const [copied, setCopied] = useState(false)

  const extOf = (p) => (p.split('.').pop() || '').toLowerCase()

  const openPreview = useCallback(async (path, key, name) => {
    setFilePath(path)
    setTabKey(key)
    setFileName(name || path.replace(/\\/g, '/').split('/').pop())
    setOpen(true)
    setContent('')
    setFmt('text')
    setError('')
    setExtracted(false)
    setCopied(false)
    const ext = extOf(path)
    // PDF e imagens são renderizados nativamente — não buscamos texto.
    if (ext === 'pdf' || IMAGE_EXTS.has(ext)) { setLoading(false); return }
    setLoading(true)
    try {
      const r = await fetch(`/api/file_content?key=${encodeURIComponent(key || '')}&path=${encodeURIComponent(path)}&t=${encodeURIComponent(T)}`)
      const j = await r.json()
      if (j.ok) {
        setContent(j.content)
        setExtracted(!!j.extracted)
        setFmt(j.fmt === 'markdown' ? 'markdown' : 'text')
      } else {
        setError(j.error || 'Erro ao carregar arquivo')
      }
    } catch (e) {
      setError('Falha na conexão: ' + e.message)
    } finally {
      setLoading(false)
    }
  }, [])

  // Registra para Message.jsx / SessionFilesPanel.jsx dispararem via useUiActions.
  useEffect(() => register('openFilePreview', openPreview), [register, openPreview])

  // Navega por wiki-link [[X]] → abre o .md irmão na mesma pasta.
  const openWiki = useCallback((target) => {
    const norm = filePath.replace(/\\/g, '/')
    const dir = norm.slice(0, norm.lastIndexOf('/'))
    const name = /\.\w{1,6}$/.test(target) ? target : `${target}.md`
    const next = dir ? `${dir}/${name}` : name
    openPreview(next, tabKey, name.split('/').pop())
  }, [filePath, tabKey, openPreview])

  async function copyContent() {
    const ok = await copyToClipboard(content)
    setCopied(ok)
    setTimeout(() => setCopied(false), 1500)
  }

  function close() { setOpen(false) }

  if (!open) return null

  const ext = extOf(filePath)
  const isMarkdown = ext === 'md' || fmt === 'markdown'
  const isCode = CODE_EXTS.has(ext)
  const isPdf = ext === 'pdf'
  const isImage = IMAGE_EXTS.has(ext)
  const isDark = state.theme === 'dark'

  const baseUrl = filePath
    ? (tabKey
        ? `/api/download?key=${encodeURIComponent(tabKey)}&path=${encodeURIComponent(filePath)}&t=${encodeURIComponent(T)}`
        : `/api/download_path?path=${encodeURIComponent(filePath)}&t=${encodeURIComponent(T)}`)
    : null
  const downloadUrl = baseUrl
  const inlineUrl = baseUrl ? `${baseUrl}&inline=1` : null

  const mdComponents = {
    a({ href, children }) {
      if (href && href.startsWith('wiki:')) {
        const target = decodeURIComponent(href.slice('wiki:'.length))
        return (
          <a href="#" onClick={(e) => { e.preventDefault(); openWiki(target) }}
             style={{ color: 'var(--blue, #3b82f6)', textDecoration: 'none', fontWeight: 600 }}>
            <Icon name="link" /> {children}
          </a>
        )
      }
      return <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>
    },
  }

  return (
    <div className="modal-overlay" onClick={close}>
      <div className="modal-sheet" onClick={e => e.stopPropagation()}>
        <div className="modal-header">
          <span className="modal-title" title={filePath}><Icon name="file" /> {fileName}</span>
          <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
            {content && !isPdf && !isImage && (
              <button className="modal-dl-btn" onClick={copyContent} title="Copiar conteúdo">
                {copied ? <><Icon name="check" />{" Copiado"}</> : <><Icon name="copy" />{" Copiar"}</>}
              </button>
            )}
            {downloadUrl && (
              <a href={downloadUrl} download={fileName} className="modal-dl-btn" title="Baixar">
                <Icon name="download" /> Baixar
              </a>
            )}
            <button className="modal-close-btn" onClick={close} title="Fechar"><Icon name="x" /></button>
          </div>
        </div>
        <div className="modal-body">
          {loading && <div className="modal-loading"><Icon name="working" /> Carregando...</div>}
          {error && <div className="modal-error"><Icon name="warn" /> {error}</div>}
          {!loading && !error && extracted && !isPdf && !isImage && (
            <div className="modal-note" style={{ fontSize: 12, opacity: 0.7, marginBottom: 8 }}>
              <Icon name="note" /> Texto extraído do documento (formatação original não preservada). Use Baixar para o arquivo completo.
            </div>
          )}

          {/* PDF: render nativo */}
          {isPdf && inlineUrl && (
            <iframe
              title={fileName}
              src={inlineUrl}
              style={{ width: '100%', height: '70vh', border: 'none', borderRadius: 8, background: '#fff' }}
            />
          )}

          {/* Imagem: render nativo */}
          {isImage && inlineUrl && (
            <div style={{ textAlign: 'center' }}>
              <img src={inlineUrl} alt={fileName}
                   style={{ maxWidth: '100%', maxHeight: '70vh', borderRadius: 8 }} />
            </div>
          )}

          {!loading && !error && content && !isPdf && !isImage && (
            isMarkdown ? (
              <div className="modal-markdown">
                <ReactMarkdown remarkPlugins={[remarkGfm]} components={mdComponents}>
                  {convertWikiLinks(content)}
                </ReactMarkdown>
              </div>
            ) : isCode ? (
              <Suspense fallback={<pre className="modal-plaintext">{content}</pre>}>
                <Highlighter
                  dark={isDark}
                  language={ext}
                  PreTag="div"
                  customStyle={{ margin: 0, borderRadius: '8px', fontSize: '12px', maxHeight: '60vh', overflow: 'auto' }}
                >
                  {content}
                </Highlighter>
              </Suspense>
            ) : (
              <pre className="modal-plaintext">{content}</pre>
            )
          )}
        </div>
      </div>
    </div>
  )
}
