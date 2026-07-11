import React, { useState, useEffect, useCallback, lazy, Suspense } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { useApp } from '../../context/AppContext'
import { useUiActions } from '../../context/UiActionsContext'
import { T } from '../../api'

const Highlighter = lazy(() => import('./Highlighter'))

const CODE_EXTS = new Set(['js','jsx','ts','tsx','py','json','html','css','md','txt','sh','bat','yaml','yml','toml','ini','env','csv','xml','java','c','cpp','h','rs','go','rb','php'])

export default function FilePreviewModal() {
  const { state } = useApp()
  const { register } = useUiActions()
  const [open, setOpen] = useState(false)
  const [filePath, setFilePath] = useState('')
  const [tabKey, setTabKey] = useState('')
  const [fileName, setFileName] = useState('')
  const [content, setContent] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const openPreview = useCallback(async (path, key, name) => {
    setFilePath(path)
    setTabKey(key)
    setFileName(name || path.replace(/\\/g, '/').split('/').pop())
    setOpen(true)
    setContent('')
    setError('')
    setLoading(true)
    try {
      const r = await fetch(`/api/file_content?key=${encodeURIComponent(key)}&path=${encodeURIComponent(path)}&t=${encodeURIComponent(T)}`)
      const j = await r.json()
      if (j.ok) {
        setContent(j.content)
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

  function close() { setOpen(false) }

  if (!open) return null

  const ext = (filePath.split('.').pop() || '').toLowerCase()
  const isMarkdown = ext === 'md'
  const isCode = CODE_EXTS.has(ext)
  const downloadUrl = filePath && tabKey
    ? `/api/download?key=${encodeURIComponent(tabKey)}&path=${encodeURIComponent(filePath)}&t=${encodeURIComponent(T)}`
    : null
  const isDark = state.theme === 'dark'

  return (
    <div className="modal-overlay" onClick={close}>
      <div className="modal-sheet" onClick={e => e.stopPropagation()}>
        <div className="modal-header">
          <span className="modal-title" title={filePath}>📄 {fileName}</span>
          <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
            {downloadUrl && (
              <a href={downloadUrl} download={fileName} className="modal-dl-btn" title="Baixar">
                ⬇️ Baixar
              </a>
            )}
            <button className="modal-close-btn" onClick={close} title="Fechar">✕</button>
          </div>
        </div>
        <div className="modal-body">
          {loading && <div className="modal-loading">⏳ Carregando...</div>}
          {error && <div className="modal-error">⚠️ {error}</div>}
          {!loading && !error && content && (
            isMarkdown ? (
              <div className="modal-markdown">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{content}</ReactMarkdown>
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
