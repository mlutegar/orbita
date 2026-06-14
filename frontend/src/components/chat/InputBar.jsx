import React, { useRef, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api, T } from '../../api'

export default function InputBar() {
  const { state, dispatch } = useApp()
  const { activeKey, tabs, stagedFile } = state
  const activeTab = activeKey ? tabs[activeKey] : null

  const [text, setText] = useState('')
  const [uploadLabel, setUploadLabel] = useState('📎')
  const [uploadDisabled, setUploadDisabled] = useState(false)
  const fileInputRef = useRef(null)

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

  return (
    <div className="send">
      <button
        id="uploadbtn"
        title="Anexar arquivo (ou Ctrl+V para colar imagem)"
        style={{ padding: '12px 14px', background: 'var(--gray)', fontSize: '18px', flexShrink: 0 }}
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
      <input
        id="entry"
        className="txt"
        placeholder="mensagem... (Ctrl+V para colar imagem)"
        autoComplete="off"
        value={text}
        onChange={e => setText(e.target.value)}
        onKeyDown={handleKeyDown}
      />
      <button id="sendbtn" onClick={sendMsg} disabled={busy}>
        {busy ? '...' : 'Enviar'}
      </button>
    </div>
  )
}
