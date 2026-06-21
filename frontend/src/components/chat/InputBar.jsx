import React, { useRef, useState, useEffect, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { api, T } from '../../api'

// ── Helpers de fila por aba ────────────────────────────────────────────────
function loadQueue(key) {
  if (!key) return []
  try { return JSON.parse(localStorage.getItem(`queue_${key}`) || '[]') } catch { return [] }
}
function saveQueue(key, arr) {
  if (!key) return
  try { localStorage.setItem(`queue_${key}`, JSON.stringify(arr)) } catch {}
}

export default function InputBar() {
  const { state, dispatch } = useApp()
  const { activeKey, tabs, stagedFile, prefillInput } = state
  const activeTab = activeKey ? tabs[activeKey] : null

  const [text, setText] = useState('')
  const [uploadLabel, setUploadLabel] = useState('📎')
  const [uploadDisabled, setUploadDisabled] = useState(false)
  const [queue, setQueue] = useState(() => loadQueue(activeKey))
  const fileInputRef = useRef(null)
  const textareaRef = useRef(null)

  // ── Rascunho por aba ────────────────────────────────────────────────────────
  const prevKeyRef = useRef(activeKey)

  useEffect(() => {
    const prevKey = prevKeyRef.current
    if (prevKey === activeKey) return

    // Salva rascunho da aba anterior
    if (prevKey) {
      if (text.trim()) {
        try { localStorage.setItem(`draft_${prevKey}`, text) } catch {}
      } else {
        try { localStorage.removeItem(`draft_${prevKey}`) } catch {}
      }
    }

    // Restaura rascunho e fila da nova aba
    const saved = activeKey
      ? (() => { try { return localStorage.getItem(`draft_${activeKey}`) || '' } catch { return '' } })()
      : ''
    setText(saved)
    setQueue(loadQueue(activeKey))
    prevKeyRef.current = activeKey
    setTimeout(() => autoResize(), 0)
  }, [activeKey]) // eslint-disable-line react-hooks/exhaustive-deps

  // Preenche o campo quando algo manda um texto pra reusar
  useEffect(() => {
    if (prefillInput !== null) {
      setText(prefillInput)
      dispatch({ type: 'SET_PREFILL', text: null })
      setTimeout(() => autoResize(), 0)
    }
  }, [prefillInput, dispatch])

  const autoResize = useCallback(() => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 160) + 'px'
  }, [])

  const busy = activeTab?.busy || false

  // ── Fila de prompts ────────────────────────────────────────────────────────
  function enqueue() {
    const t = text.trim()
    if (!t) return
    const next = [...queue, t]
    setQueue(next)
    saveQueue(activeKey, next)
    setText('')
    setTimeout(() => autoResize(), 0)
  }

  function dequeue(idx) {
    // Remove da fila e preenche o input com o item clicado
    const item = queue[idx]
    const next = queue.filter((_, i) => i !== idx)
    setQueue(next)
    saveQueue(activeKey, next)
    setText(item)
    setTimeout(() => { autoResize(); textareaRef.current?.focus() }, 0)
  }

  function removeFromQueue(idx) {
    const next = queue.filter((_, i) => i !== idx)
    setQueue(next)
    saveQueue(activeKey, next)
  }

  function addMsg(type, msgText) {
    if (!activeTab) return
    const it = { type, text: msgText }
    dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, items: [...(activeTab.items || []), it] } })
  }

  function sendMsg() {
    const t = text.trim()
    if (!t && !stagedFile) return
    if (!activeTab) return
    if (busy) { addMsg('sys', '(aguarde a resposta atual desta aba)'); return }
    // Limpa rascunho salvo ao enviar
    try { localStorage.removeItem(`draft_${activeKey}`) } catch {}
    setText('')
    setTimeout(() => autoResize(), 0)
    const body = { key: activeKey }
    if (t) body.text = t
    if (stagedFile) body.file_path = stagedFile.path
    dispatch({ type: 'SET_STAGED_FILE', file: null })
    api('/api/send', body)
  }

  async function uploadFile(e) {
    const file = e.target.files[0]
    if (!file) return
    e.target.value = ''
    if (!activeTab) return
    if (busy) { addMsg('sys', '(aguarde a resposta atual desta aba)'); return }

    setUploadLabel('⏳')
    setUploadDisabled(true)

    try {
      const fd = new FormData()
      fd.append('file', file)
      const r = await fetch('/api/upload?t=' + encodeURIComponent(T), { method: 'POST', body: fd })
      const j = await r.json()
      if (j.ok) {
        dispatch({ type: 'SET_STAGED_FILE', file: { name: j.name, path: j.path } })
      } else {
        addMsg('error', 'Erro no upload: ' + (j.error || 'desconhecido'))
      }
    } catch (err) {
      addMsg('error', 'Falha no upload: ' + err)
    } finally {
      setUploadLabel('📎')
      setUploadDisabled(false)
    }
  }

  const estTokens = text.length > 0 ? Math.max(1, Math.round(text.length / 4)) : 0
  const estCost = estTokens > 0 ? (estTokens / 1_000_000 * 3) : 0

  const canEnqueue = busy && text.trim().length > 0

  return (
    <div className="send-wrap">
      {/* ── Fila de prompts ── */}
      {queue.length > 0 && (
        <div className="prompt-queue">
          <span className="prompt-queue-label">Fila</span>
          {queue.map((item, i) => (
            <div key={i} className="prompt-queue-chip" title={item}>
              <button className="prompt-queue-use" onClick={() => dequeue(i)}>
                <span className="prompt-queue-text">{item}</span>
              </button>
              <button className="prompt-queue-remove" onClick={() => removeFromQueue(i)} title="Remover">×</button>
            </div>
          ))}
        </div>
      )}

      <div className="send">
        <button
          className="icon-btn"
          title="Anexar arquivo (ou Ctrl+V para colar imagem)"
          disabled={uploadDisabled}
          onClick={() => fileInputRef.current && fileInputRef.current.click()}
        >
          {uploadLabel}
        </button>
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.png,.jpg,.jpeg,.gif,.webp,.bmp,.md,.txt,.csv,.json,.py,.js,.ts,.html,.css"
          style={{ display: 'none' }}
          onChange={uploadFile}
        />

        <textarea
          ref={textareaRef}
          id="entry"
          className="txt"
          rows={1}
          placeholder={busy ? 'escreva para enfileirar...' : 'mensagem...'}
          autoComplete="off"
          value={text}
          onChange={e => { setText(e.target.value); autoResize() }}
        />

        {canEnqueue && (
          <button
            className="enqueue-btn"
            onClick={enqueue}
            title="Salvar na fila (enviar depois)"
          >
            +
          </button>
        )}

        <button
          className="send-btn"
          onClick={sendMsg}
          disabled={busy}
          title="Enviar"
        >
          {busy ? '…' : '↑'}
        </button>
      </div>

      {estTokens > 0 && (
        <div className="tok-estimate">
          ~{estTokens.toLocaleString()} tok
          {estCost >= 0.0001 && (
            <span style={{ marginLeft: '6px', opacity: 0.6 }}>(~${estCost.toFixed(4)})</span>
          )}
        </div>
      )}
    </div>
  )
}
