import React, { useRef, useState, useEffect, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { api, T } from '../../api'

export default function InputBar() {
  const { state, dispatch } = useApp()
  const { activeKey, tabs, stagedFile, prefillInput } = state
  const activeTab = activeKey ? tabs[activeKey] : null

  const [text, setText] = useState('')
  const [uploadLabel, setUploadLabel] = useState('📎')
  const [uploadDisabled, setUploadDisabled] = useState(false)
  const fileInputRef = useRef(null)
  const textareaRef = useRef(null)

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
    setText('')
    setTimeout(() => autoResize(), 0)
    const body = { path: activeTab.path }
    if (t) body.text = t
    if (stagedFile) body.file_path = stagedFile.path
    dispatch({ type: 'SET_STAGED_FILE', file: null })
    api('/api/send', body)
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMsg()
    }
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

  return (
    <div className="send-wrap">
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
          placeholder="mensagem... (Shift+Enter para nova linha)"
          autoComplete="off"
          value={text}
          onChange={e => { setText(e.target.value); autoResize() }}
          onKeyDown={handleKeyDown}
        />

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
