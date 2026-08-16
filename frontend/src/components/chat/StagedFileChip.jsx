import React, { useState } from 'react'
import { useApp } from '../../context/AppContext'
import { abortUpload } from '../../utils/uploads'

function fileIcon(name, type) {
  if (!name) return '📎'
  if (type?.startsWith('image/')) return '🖼️'
  if (type === 'application/pdf' || name.endsWith('.pdf')) return '📄'
  if (name.match(/\.(js|ts|jsx|tsx|py|rb|go|java|c|cpp|cs|rs|swift|kt|php|sh|bash|sql|r)$/i)) return '💻'
  if (name.match(/\.(json|yaml|yml|toml|xml|env|ini|cfg)$/i)) return '⚙️'
  if (name.match(/\.(md|txt|log|html|css)$/i)) return '📝'
  if (name.match(/\.(zip|rar|7z|tar|gz|bz2)$/i)) return '🗜️'
  if (name.match(/\.(docx?|xlsx?|pptx?|odt|ods)$/i)) return '📋'
  return '📎'
}

function fileTypeLabel(name, type) {
  if (!name) return 'Arquivo'
  if (type?.startsWith('image/')) return 'Imagem'
  if (name.endsWith('.pdf')) return 'PDF'
  if (name.match(/\.(zip|rar|7z|tar|gz)$/i)) return 'Arquivo compactado'
  if (name.match(/\.(docx?)$/i)) return 'Documento Word'
  if (name.match(/\.(xlsx?)$/i)) return 'Planilha Excel'
  if (name.match(/\.(pptx?)$/i)) return 'Apresentação PowerPoint'
  if (name.match(/\.(js|ts|jsx|tsx|py|rb|go|java|c|cpp|cs|rs|swift|kt|php|sh|sql)$/i)) return 'Código-fonte'
  if (name.match(/\.(md|txt|log)$/i)) return 'Texto'
  if (name.match(/\.(json|yaml|yml|toml|xml)$/i)) return 'Config / dados'
  return 'Arquivo'
}

function formatSize(bytes) {
  if (!bytes) return ''
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

export default function StagedFileChip() {
  const { state, dispatch } = useApp()
  const { stagedFiles } = state

  function removeFile(f) {
    if (f.loading) abortUpload(f.id)           // cancela upload em andamento
    if (f.previewUrl) URL.revokeObjectURL(f.previewUrl)
    dispatch({ type: 'REMOVE_STAGED_FILE', id: f.id })
  }

  if (!stagedFiles || stagedFiles.length === 0) return <div className="filechip" />

  return (
    <div className="filechips">
      {stagedFiles.map((f) => {
        const icon = fileIcon(f.name, f.type)
        const size = formatSize(f.size)
        const tooBig = f.size > 10 * 1024 * 1024
        const pct = typeof f.progress === 'number' ? f.progress : 0
        const tooltip = [
          fileTypeLabel(f.name, f.type),
          size ? `${size}` : '',
          tooBig ? '⚠️ arquivo grande' : '',
        ].filter(Boolean).join(' · ')
        return (
          <div
            key={f.id}
            className={
              'filechip on' +
              (f.loading ? ' filechip--loading' : '') +
              (!f.loading && tooBig ? ' filechip--warn' : '')
            }
            title={tooltip}
          >
            {f.previewUrl
              ? <img className="chipthumb" src={f.previewUrl} alt="" />
              : <span className="chipicon">{f.loading ? '⏳' : icon}</span>}

            <span className="chipname" title={f.name}>
              {f.name}
              {f.loading
                ? <span className="chipsize"> · {pct}%</span>
                : size && <span className="chipsize"> · {size}</span>}
              {!f.loading && tooBig && <span className="chipwarn"> ⚠️ arquivo grande</span>}
              {f.loading && (
                <span className="chipprogress"><span className="chipprogress-bar" style={{ width: pct + '%' }} /></span>
              )}
            </span>

            <button className="chipdel" onClick={() => removeFile(f)}>
              {f.loading ? '✕ cancelar' : '✕ remover'}
            </button>
          </div>
        )
      })}
    </div>
  )
}
