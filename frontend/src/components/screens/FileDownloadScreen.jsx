import React, { useState } from 'react'
import { useApp } from '../../context/AppContext'
import { T } from '../../api'

const canShare = !!(navigator.share)

export default function FileDownloadScreen({ active }) {
  const { dispatch } = useApp()
  const [path, setPath]         = useState('')
  const [error, setError]       = useState('')
  const [sharing, setSharing]   = useState(false)
  const [tip, setTip]           = useState('')

  function close() {
    dispatch({ type: 'SET_SCREEN', screen: 'home' })
  }

  function buildUrl(p) {
    return `/api/download_path?path=${encodeURIComponent(p)}&t=${T}`
  }

  function validate() {
    const p = path.trim()
    if (!p) { setError('Digite o caminho do arquivo'); return null }
    setError('')
    return p
  }

  function download() {
    const p = validate()
    if (!p) return
    const a = document.createElement('a')
    a.href = buildUrl(p)
    a.download = ''
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
  }

  async function share() {
    const p = validate()
    if (!p) return
    setSharing(true)
    setTip('')
    const fileName = p.split(/[\\/]/).pop()
    try {
      const res = await fetch(buildUrl(p))
      if (!res.ok) { setError('Arquivo não encontrado no servidor'); return }
      const blob = await res.blob()
      const file = new File([blob], fileName, { type: blob.type || 'application/octet-stream' })

      if (canShare && navigator.canShare({ files: [file] })) {
        // Compartilhamento nativo com o arquivo (funciona em HTTPS / PWA instalada)
        await navigator.share({ files: [file], title: fileName })
      } else if (canShare) {
        // Tenta compartilhar só o nome (sem arquivo)
        await navigator.share({ title: fileName, text: fileName })
      } else {
        // HTTP sem Web Share API: baixa o arquivo e orienta o usuário
        const a = document.createElement('a')
        a.href = URL.createObjectURL(blob)
        a.download = fileName
        document.body.appendChild(a)
        a.click()
        document.body.removeChild(a)
        setTimeout(() => URL.revokeObjectURL(a.href), 5000)
        setTip('Arquivo baixado! Abra o app Arquivos/Downloads e compartilhe de lá para o WhatsApp 📂')
      }
    } catch (e) {
      if (e.name !== 'AbortError') setError('Erro: ' + e.message)
    } finally {
      setSharing(false)
    }
  }

  return (
    <div className={'scr' + (active ? ' on' : '')} id="screen-file-download">
      <div className="top">
        <button onClick={close}>‹ Voltar</button>
        <div className="title">Baixar arquivo do PC</div>
      </div>
      <div className="pad" style={{ flex: 1, overflow: 'auto', display: 'flex', flexDirection: 'column', gap: 16 }}>
        <div style={{ background: 'var(--card)', padding: 16, borderRadius: 12 }}>
          <h3 style={{ margin: '0 0 10px 0' }}>Caminho absoluto do arquivo</h3>
          <p style={{ margin: '0 0 12px 0', color: 'var(--muted)', fontSize: 14 }}>
            Cole o caminho completo do arquivo no seu PC.<br />
            Ex: <code style={{ fontSize: 12 }}>C:\Users\mlute\docs\arquivo.pdf</code>
          </p>
          <input
            className="txt"
            placeholder="C:\Users\..."
            value={path}
            onChange={e => { setPath(e.target.value); setError('') }}
            onKeyDown={e => e.key === 'Enter' && download()}
            style={{ marginBottom: error ? 8 : 12 }}
          />
          {error && (
            <p style={{ color: 'var(--red)', fontSize: 13, margin: '0 0 12px 0' }}>{error}</p>
          )}

          {/* Botões lado a lado */}
          <div style={{ display: 'flex', gap: 10 }}>
            <button
              onClick={download}
              style={{
                flex: 1, background: 'var(--blue)', padding: 14, borderRadius: 10,
                fontSize: 15, fontWeight: 600,
              }}
            >
              ⬇ Baixar
            </button>
            <button
              onClick={share}
              disabled={sharing}
              style={{
                flex: 1, background: 'var(--green)', padding: 14, borderRadius: 10,
                fontSize: 15, fontWeight: 600, opacity: sharing ? 0.6 : 1,
              }}
            >
              {sharing ? '⏳ Carregando…' : '↗ Compartilhar'}
            </button>
          </div>

          {tip && (
            <p style={{ margin: '10px 0 0', color: 'var(--blue)', fontSize: 13, lineHeight: 1.5 }}>
              {tip}
            </p>
          )}
        </div>

        <div style={{ background: 'var(--card)', padding: 16, borderRadius: 12 }}>
          <h3 style={{ margin: '0 0 8px 0', fontSize: 14 }}>💡 Como encontrar o caminho</h3>
          <ul style={{ margin: 0, paddingLeft: 20, color: 'var(--muted)', fontSize: 13, lineHeight: 1.6 }}>
            <li>No Explorador de Arquivos: clique na barra de endereço</li>
            <li>No terminal: <code>cd</code> na pasta e <code>echo %cd%\arquivo</code></li>
            <li>Clique direito no arquivo → Propriedades → Local</li>
          </ul>
        </div>
      </div>
    </div>
  )
}
