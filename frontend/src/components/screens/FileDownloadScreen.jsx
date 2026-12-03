import React, { useState, useEffect, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { T } from '../../api'
import Icon from '../Icon'

const canShare = !!(navigator.share)
const HISTORY_KEY = 'dl_path_history'
const HISTORY_MAX = 10

function loadHistory() {
  try { return JSON.parse(localStorage.getItem(HISTORY_KEY) || '[]') } catch { return [] }
}
function saveHistory(path) {
  try {
    const prev = loadHistory().filter(p => p !== path)
    localStorage.setItem(HISTORY_KEY, JSON.stringify([path, ...prev].slice(0, HISTORY_MAX)))
  } catch {}
}

export default function FileDownloadScreen({ active }) {
  const { state, dispatch } = useApp()
  const [path, setPath]           = useState('')
  const [error, setError]         = useState('')
  const [downloading, setDownloading] = useState(false)
  const [sharing, setSharing]     = useState(false)
  const [progress, setProgress]   = useState(null)   // 0-100 ou null
  const [tip, setTip]             = useState('')
  const [history, setHistory]     = useState(loadHistory)
  const [showHistory, setShowHistory] = useState(false)
  const [denied, setDenied]       = useState(false)   // erro de 'acesso negado'
  const [addingRoot, setAddingRoot] = useState(false)

  // Pré-preenche o caminho quando vem do botão 📥 do chat
  useEffect(() => {
    if (active && state.downloadPath) {
      setPath(state.downloadPath)
      setError('')
      setTip('')
      setProgress(null)
      dispatch({ type: 'SET_DOWNLOAD_PATH', path: null })
    }
  }, [active, state.downloadPath]) // eslint-disable-line react-hooks/exhaustive-deps

  function close() {
    dispatch({ type: 'SET_SCREEN', screen: 'picker' })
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

  // Faz fetch com rastreamento de progresso via ReadableStream
  const fetchWithProgress = useCallback(async (url) => {
    const res = await fetch(url)
    if (!res.ok) {
      let msg = `Erro ${res.status}`
      try { const data = await res.json(); msg = data.error || msg } catch {}
      if (res.status === 403) setDenied(true)
      throw new Error(msg)
    }
    const contentLength = res.headers.get('Content-Length')
    const total = contentLength ? parseInt(contentLength, 10) : 0
    const reader = res.body.getReader()
    const chunks = []
    let received = 0
    setProgress(total > 0 ? 0 : null)  // só mostra barra se souber o total
    // eslint-disable-next-line no-constant-condition
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      chunks.push(value)
      received += value.length
      if (total > 0) setProgress(Math.min(99, Math.round(received / total * 100)))
    }
    setProgress(100)
    const blob = new Blob(chunks)
    return { blob, contentType: res.headers.get('Content-Type') || '' }
  }, [])

  async function addRootAndRetry() {
    const p = path.trim()
    if (!p) return
    setAddingRoot(true)
    try {
      const res = await fetch(`/api/add_scan_root?t=${T}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: p }),
      })
      const j = await res.json()
      if (res.ok && j.ok) {
        setDenied(false)
        setError('')
        dispatch({ type: 'SET_FLASH', flash: { text: 'Pasta adicionada às permitidas', kind: 'ok' } })
        download()
      } else {
        setError(j.error || 'Falha ao adicionar pasta')
      }
    } catch (e) {
      setError('Falha ao adicionar pasta: ' + e.message)
    } finally {
      setAddingRoot(false)
    }
  }

  async function download() {
    const p = validate()
    if (!p) return
    setDenied(false)
    setDownloading(true)
    setTip('')
    const fileName = p.split(/[\\/]/).pop()
    try {
      const { blob, contentType } = await fetchWithProgress(buildUrl(p))
      const finalBlob = contentType && !blob.type ? new Blob([blob], { type: contentType }) : blob
      const a = document.createElement('a')
      a.href = URL.createObjectURL(finalBlob)
      a.download = fileName
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      setTimeout(() => URL.revokeObjectURL(a.href), 5000)
      saveHistory(p)
      setHistory(loadHistory())
      dispatch({ type: 'SET_FLASH', flash: { text: `${fileName} baixado`, kind: 'ok' } })
    } catch (e) {
      setError(e.message || 'Erro ao baixar')
    } finally {
      setDownloading(false)
      setTimeout(() => setProgress(null), 800)
    }
  }

  async function share() {
    const p = validate()
    if (!p) return
    setSharing(true)
    setTip('')
    const fileName = p.split(/[\\/]/).pop()
    try {
      const { blob } = await fetchWithProgress(buildUrl(p))
      const file = new File([blob], fileName, { type: blob.type || 'application/octet-stream' })

      if (canShare && navigator.canShare({ files: [file] })) {
        await navigator.share({ files: [file], title: fileName })
        saveHistory(p)
        setHistory(loadHistory())
      } else if (canShare) {
        await navigator.share({ title: fileName, text: fileName })
      } else {
        const a = document.createElement('a')
        a.href = URL.createObjectURL(blob)
        a.download = fileName
        document.body.appendChild(a)
        a.click()
        document.body.removeChild(a)
        setTimeout(() => URL.revokeObjectURL(a.href), 5000)
        setTip('Arquivo baixado! Abra o app Arquivos/Downloads e compartilhe de lá para o WhatsApp')
        saveHistory(p)
        setHistory(loadHistory())
      }
    } catch (e) {
      if (e.name !== 'AbortError') setError(e.message || 'Erro ao compartilhar')
    } finally {
      setSharing(false)
      setTimeout(() => setProgress(null), 800)
    }
  }

  function clearHistory() {
    try { localStorage.removeItem(HISTORY_KEY) } catch {}
    setHistory([])
  }

  const busy = downloading || sharing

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
            onKeyDown={e => e.key === 'Enter' && !busy && download()}
            style={{ marginBottom: error ? 8 : 12 }}
          />
          {error && (
            <p style={{ color: 'var(--red)', fontSize: 13, margin: '0 0 12px 0' }}>{error}</p>
          )}
          {denied && (
            <button
              onClick={addRootAndRetry}
              disabled={addingRoot}
              style={{
                width: '100%', background: 'var(--card-hover, var(--z700))',
                border: '1px solid var(--blue, #3b82f6)', color: 'var(--blue, #3b82f6)',
                padding: 12, borderRadius: 10, fontSize: 14, fontWeight: 600,
                marginBottom: 12, cursor: addingRoot ? 'default' : 'pointer',
              }}
            >
              {addingRoot ? <><Icon name="working" />{" Adicionando…"}</> : <><Icon name="plus" />{" Permitir esta pasta e tentar de novo"}</>}
            </button>
          )}

          {/* Barra de progresso */}
          {progress !== null && (
            <div style={{ height: 6, background: 'var(--border, var(--z700))', borderRadius: 3, marginBottom: 12, overflow: 'hidden' }}>
              <div style={{
                height: '100%', borderRadius: 3,
                background: 'var(--blue, #3b82f6)',
                width: `${progress}%`,
                transition: 'width 0.15s ease',
              }} />
            </div>
          )}

          {/* Botões lado a lado */}
          <div style={{ display: 'flex', gap: 10 }}>
            <button
              onClick={download}
              disabled={busy}
              style={{
                flex: 1, background: 'var(--blue)', padding: 14, borderRadius: 10,
                fontSize: 15, fontWeight: 600, opacity: busy ? 0.6 : 1,
              }}
            >
              {downloading ? (progress !== null ? <><Icon name="working" />{" "}{progress}{"%"}</> : <><Icon name="working" />{" Baixando…"}</>) : <><Icon name="download" />{" Baixar"}</>}
            </button>
            <button
              onClick={share}
              disabled={busy}
              style={{
                flex: 1, background: 'var(--green)', padding: 14, borderRadius: 10,
                fontSize: 15, fontWeight: 600, opacity: busy ? 0.6 : 1,
              }}
            >
              {sharing ? (progress !== null ? <><Icon name="working" />{" "}{progress}{"%"}</> : <><Icon name="working" />{" Carregando…"}</>) : <><Icon name="external" />{" Compartilhar"}</>}
            </button>
          </div>

          {tip && (
            <p style={{ margin: '10px 0 0', color: 'var(--blue)', fontSize: 13, lineHeight: 1.5 }}>
              {tip}
            </p>
          )}
        </div>

        {/* Histórico de downloads */}
        {history.length > 0 && (
          <div style={{ background: 'var(--card)', padding: 16, borderRadius: 12 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
              <button
                onClick={() => setShowHistory(h => !h)}
                style={{ background: 'none', border: 'none', cursor: 'pointer', fontSize: 14, fontWeight: 600, color: 'var(--fg)', padding: 0 }}
              >
                <Icon name="clock" /> Recentes {showHistory ? <Icon name="chevron-up" /> : <Icon name="chevron-down" />}
              </button>
              {showHistory && (
                <button
                  onClick={clearHistory}
                  style={{ background: 'none', border: 'none', cursor: 'pointer', fontSize: 12, color: 'var(--muted)', padding: 0 }}
                >
                  Limpar
                </button>
              )}
            </div>
            {showHistory && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                {history.map((p, i) => (
                  <button
                    key={i}
                    onClick={() => { setPath(p); setError('') }}
                    style={{
                      background: 'var(--bg)', border: '1px solid var(--border, var(--z700))',
                      borderRadius: 8, padding: '8px 10px', cursor: 'pointer',
                      textAlign: 'left', fontSize: 12, color: 'var(--muted)',
                      wordBreak: 'break-all',
                    }}
                  >
                    {p.split(/[\\/]/).pop()}<br />
                    <span style={{ fontSize: 10, opacity: 0.6 }}>{p}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        <div style={{ background: 'var(--card)', padding: 16, borderRadius: 12 }}>
          <h3 style={{ margin: '0 0 8px 0', fontSize: 14 }}><Icon name="idea" /> Como encontrar o caminho</h3>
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
