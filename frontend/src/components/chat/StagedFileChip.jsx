import React from 'react'
import { useApp } from '../../context/AppContext'
import { abortUpload } from '../../utils/uploads'
import Icon from '../Icon'

function fileIcon(name, type) {
  if (!name) return 'clip'
  if (type?.startsWith('image/')) return 'image'
  if (type === 'application/pdf' || name.endsWith('.pdf')) return 'file'
  if (name.match(/\.(js|ts|jsx|tsx|py|rb|go|java|c|cpp|cs|rs|swift|kt|php|sh|bash|sql|r)$/i)) return 'laptop'
  if (name.match(/\.(json|yaml|yml|toml|xml|env|ini|cfg)$/i)) return 'settings'
  if (name.match(/\.(md|txt|log|html|css)$/i)) return 'note'
  if (name.match(/\.(zip|rar|7z|tar|gz|bz2)$/i)) return 'archive'
  if (name.match(/\.(docx?|xlsx?|pptx?|odt|ods)$/i)) return 'copy'
  return 'clip'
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

  // Alterna entre os 3 modos: arquivo → arquivo+resumo → só texto → arquivo
  const MODE_CYCLE = { file: 'file_summary', file_summary: 'text', text: 'file' }
  const MODE_LABEL = { file: 'arquivo', file_summary: '+resumo', text: 'só texto' }
  const MODE_HINT = {
    file: 'Arquivo (padrão — grava no projeto)',
    file_summary: 'Arquivo + resumo (grava e injeta uma prévia do conteúdo)',
    text: 'Só o texto (comportamento antigo — não grava arquivo)',
  }
  function toggleMode(f) {
    const cur = MODE_CYCLE[f.mode] ? f.mode : 'file'
    dispatch({ type: 'UPDATE_STAGED_FILE', id: f.id, patch: { mode: MODE_CYCLE[cur] } })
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
          tooBig ? 'arquivo grande' : '',
        ].filter(Boolean).join(' · ')
        return (
          <div
            key={f.id}
            className={
              'filechip on' +
              (f.loading ? ' filechip--loading' : '') +
              (f.failed ? ' filechip--error' : '') +
              (!f.loading && !f.failed && tooBig ? ' filechip--warn' : '')
            }
            title={f.failed ? ('Falhou: ' + (f.error || 'erro no upload')) : tooltip}
            style={f.failed ? { borderColor: 'rgb(220 38 38)', color: 'rgb(248 113 113)' } : undefined}
          >
            {f.previewUrl && !f.failed
              ? <img
                  className="chipthumb"
                  src={f.previewUrl}
                  alt=""
                  onError={(e) => { e.currentTarget.style.display = 'none' }}
                />
              : <span className="chipicon">{f.failed ? <Icon name="warn" /> : f.loading ? <Icon name="working" /> : <Icon name={icon} />}</span>}

            <span className="chipname" title={f.name}>
              {f.name}
              {f.failed
                ? <span className="chipsize"> · falhou</span>
                : f.loading
                  ? <span className="chipsize"> · {pct}%</span>
                  : size && <span className="chipsize"> · {size}</span>}
              {!f.loading && !f.failed && tooBig && <span className="chipwarn"> <Icon name="warn" /> arquivo grande</span>}
              {f.loading && (
                <span className="chipprogress"><span className="chipprogress-bar" style={{ width: pct + '%' }} /></span>
              )}
            </span>

            {!f.loading && !f.failed && (
              <button
                className="chipmode"
                onClick={() => toggleMode(f)}
                title={'Enviar como: ' + (MODE_HINT[f.mode] || MODE_HINT.file) + '. Toque para alternar.'}
                style={{ fontSize: 10, opacity: 0.8 }}
              >
                {MODE_LABEL[f.mode] || MODE_LABEL.file}
              </button>
            )}
            <button className="chipdel" onClick={() => removeFile(f)}>
              {f.loading ? <><Icon name="x" />{" cancelar"}</> : <><Icon name="x" />{" remover"}</>}
            </button>
          </div>
        )
      })}
    </div>
  )
}
