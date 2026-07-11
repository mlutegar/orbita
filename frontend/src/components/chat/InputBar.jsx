import React, { useRef, useState, useEffect, useLayoutEffect, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { api, T } from '../../api'
import { haptic } from '../../utils/haptics'
import { withShortcut } from '../../hooks/shortcuts'

// ── Helpers de fila por aba ────────────────────────────────────────────────
function loadQueue(key) {
  if (!key) return []
  try { return JSON.parse(localStorage.getItem(`queue_${key}`) || '[]') } catch { return [] }
}
function saveQueue(key, arr) {
  if (!key) return
  try { localStorage.setItem(`queue_${key}`, JSON.stringify(arr)) } catch {}
}

// ── Detecta suporte a MediaRecorder (gravação de áudio) ───────────────────
const MEDIA_RECORDER_SUPPORTED = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder)

export default function InputBar() {
  const { state, dispatch } = useApp()
  const { activeKey, tabs, stagedFile, prefillInput, sseDisconnected } = state
  const activeTab = activeKey ? tabs[activeKey] : null

  const [text, setText] = useState('')
  const [uploadLabel, setUploadLabel] = useState('📎')
  const [uploadDisabled, setUploadDisabled] = useState(false)
  const [queue, setQueue] = useState(() => loadQueue(activeKey))
  // ── Voz (MediaRecorder → Whisper) ────────────────────────────────────────
  const [voiceActive, setVoiceActive]       = useState(false)
  const [voiceTranscribing, setVoiceTranscribing] = useState(false)
  const [voiceError, setVoiceError]         = useState(null)
  const mediaRecorderRef = useRef(null)
  const audioChunksRef   = useRef([])
  const textBeforeVoice  = useRef(null)
  // ── Melhorar prompt ───────────────────────────────────────────────────────
  const [improving, setImproving] = useState(false)
  const [improveError, setImproveError] = useState(null)
  const fileInputRef = useRef(null)
  const textareaRef = useRef(null)

  // ── Rascunho por aba ────────────────────────────────────────────────────────
  const prevKeyRef = useRef(activeKey)

  useEffect(() => {
    const prevKey = prevKeyRef.current
    if (prevKey === activeKey) return

    // Salva rascunho da aba anterior e atualiza indicador
    if (prevKey) {
      if (text.trim()) {
        try { localStorage.setItem(`draft_${prevKey}`, text) } catch {}
        dispatch({ type: 'SET_TAB_DRAFT', key: prevKey, hasDraft: true })
      } else {
        try { localStorage.removeItem(`draft_${prevKey}`) } catch {}
        dispatch({ type: 'SET_TAB_DRAFT', key: prevKey, hasDraft: false })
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

  const autoResize = useCallback(() => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 160) + 'px'
  }, [])

  // Ao focar (teclado abrindo no celular), garante que o campo suba pra logo
  // acima do teclado depois da animação do teclado.
  const onInputFocus = useCallback(() => {
    setTimeout(() => {
      textareaRef.current?.scrollIntoView({ block: 'end', behavior: 'smooth' })
    }, 300)
  }, [])

  // Preenche o campo quando algo manda um texto pra reusar
  // useLayoutEffect garante que o resize roda após o DOM atualizar (importante no mobile)
  useLayoutEffect(() => {
    if (prefillInput !== null) {
      setText(prefillInput)
      dispatch({ type: 'SET_PREFILL', text: null })
      setTimeout(() => autoResize(), 0)
    }
  }, [prefillInput, dispatch, autoResize])

  // ── Para gravação ao trocar de aba ──────────────────────────────────────
  useEffect(() => {
    return () => { stopVoice() }
  }, [activeKey]) // eslint-disable-line react-hooks/exhaustive-deps

  function stopVoice() {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      try { mediaRecorderRef.current.stop() } catch {}
    }
    mediaRecorderRef.current = null
    audioChunksRef.current = []
    setVoiceActive(false)
  }

  async function sendAudioForTranscription(chunks, mimeType) {
    setVoiceTranscribing(true)
    try {
      const blob = new Blob(chunks, { type: mimeType })
      const ext = mimeType.includes('ogg') ? '.ogg' : mimeType.includes('mp4') ? '.m4a' : mimeType.includes('wav') ? '.wav' : '.webm'
      const fd = new FormData()
      fd.append('audio', blob, 'audio' + ext)
      const res = await fetch('/api/transcribe?t=' + encodeURIComponent(T), { method: 'POST', body: fd })
      const j = await res.json()
      if (j.ok && j.text) {
        const sep = text && !text.endsWith(' ') ? ' ' : ''
        const newText = (text + sep + j.text).trimStart()
        setText(newText)
        setTimeout(() => autoResize(), 0)
      } else {
        setVoiceError(j.error || 'Erro na transcrição')
        setTimeout(() => setVoiceError(null), 5000)
      }
    } catch (err) {
      setVoiceError('Falha na transcrição: ' + err.message)
      setTimeout(() => setVoiceError(null), 5000)
    } finally {
      setVoiceTranscribing(false)
    }
  }

  async function toggleVoice() {
    // Se está gravando → para e transcreve
    if (voiceActive) {
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
        mediaRecorderRef.current.stop()  // dispara onstop → transcreve
      }
      setVoiceActive(false)
      return
    }

    if (!MEDIA_RECORDER_SUPPORTED) {
      setVoiceError('Seu navegador não suporta gravação de áudio.')
      setTimeout(() => setVoiceError(null), 4000)
      return
    }

    setVoiceError(null)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      audioChunksRef.current = []

      // Escolhe o melhor formato suportado
      const preferredTypes = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/ogg', 'audio/mp4']
      const mimeType = preferredTypes.find(t => MediaRecorder.isTypeSupported(t)) || ''

      const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : {})
      mediaRecorderRef.current = recorder

      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) audioChunksRef.current.push(e.data)
      }

      recorder.onstop = () => {
        // Para as tracks do microfone
        stream.getTracks().forEach(t => t.stop())
        const chunks = audioChunksRef.current
        audioChunksRef.current = []
        mediaRecorderRef.current = null
        if (chunks.length > 0) {
          sendAudioForTranscription(chunks, mimeType || 'audio/webm')
        }
      }

      recorder.start(250) // coleta chunks a cada 250ms
      setVoiceActive(true)
    } catch (err) {
      if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
        setVoiceError('Permissão de microfone negada. Verifique as configurações do navegador.')
      } else {
        setVoiceError('Erro ao acessar microfone: ' + err.message)
      }
      setVoiceActive(false)
    }
  }

  async function improvePrompt() {
    const t = text.trim()
    if (!t || improving) return
    // Para a gravação se estiver ativa antes de melhorar
    if (voiceActive) { stopVoice() }
    setImproving(true)
    setImproveError(null)
    try {
      const r = await fetch('/api/improve_prompt?t=' + encodeURIComponent(T), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: t }),
      })
      const j = await r.json()
      if (j.ok && j.improved) {
        setText(j.improved)
        textBeforeVoice.current = j.improved
        setTimeout(() => { autoResize(); textareaRef.current?.focus() }, 0)
      } else {
        setImproveError(j.error || 'Erro ao melhorar prompt')
      }
    } catch (err) {
      setImproveError('Falha na conexão: ' + err.message)
      setTimeout(() => setImproveError(null), 4000)
    } finally {
      setImproving(false)
    }
  }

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

  // Drena fila automaticamente quando reconecta (#8)
  const prevDisconnected = React.useRef(false)
  useEffect(() => {
    if (prevDisconnected.current && !sseDisconnected && queue.length > 0 && !busy && activeTab) {
      // Reconectou e há itens na fila — envia o primeiro e deixa o resto para o próximo ciclo
      const first = queue[0]
      const next = queue.slice(1)
      setQueue(next)
      saveQueue(activeKey, next)
      api('/api/send', { key: activeKey, text: first })
    }
    prevDisconnected.current = sseDisconnected
  }, [sseDisconnected]) // eslint-disable-line react-hooks/exhaustive-deps

  function sendMsg() {
    const t = text.trim()
    if (!t && !stagedFile) return
    if (!activeTab) return
    if (busy) { addMsg('sys', '(aguarde a resposta atual desta aba)'); return }
    // Se desconectado, enfileira em vez de enviar (#8)
    if (sseDisconnected) {
      if (t) {
        const next = [...queue, t]
        setQueue(next)
        saveQueue(activeKey, next)
        setText('')
        setTimeout(() => autoResize(), 0)
        addMsg('sys', '⏳ Sem conexão — mensagem na fila (será enviada ao reconectar)')
      }
      return
    }
    // Limpa rascunho salvo ao enviar
    try { localStorage.removeItem(`draft_${activeKey}`) } catch {}
    setText('')
    setTimeout(() => autoResize(), 0)
    const body = { key: activeKey }
    if (t) body.text = t
    if (stagedFile) body.file_path = stagedFile.path
    dispatch({ type: 'SET_STAGED_FILE', file: null })
    haptic()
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

  const canEnqueue = text.trim().length > 0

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
        <div className="send-input-row">
          <textarea
            ref={textareaRef}
            id="entry"
            className="txt"
            rows={1}
            autoComplete="off"
            value={text}
            onFocus={onInputFocus}
            onChange={e => {
              // Se mudar manualmente durante a gravação, cancela o contexto de voz
              if (voiceActive) textBeforeVoice.current = e.target.value
              setText(e.target.value)
              autoResize()
            }}
            onKeyDown={e => {
              // Ctrl+Enter / Cmd+Enter envia; Enter sozinho continua quebrando linha
              if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                e.preventDefault()
                if (voiceActive) stopVoice()
                sendMsg()
              }
            }}
          />
          {!text && (
            <div className="send-placeholder" aria-hidden="true">
              {voiceActive ? '🎤 gravando...' : voiceTranscribing ? '⏳ transcrevendo...' : busy ? 'escreva para enfileirar...' : 'mensagem...'}
            </div>
          )}
        </div>

        <div className="send-actions">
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

          <div className="send-actions-right">
            {canEnqueue && (
              <button
                className="enqueue-btn"
                onClick={enqueue}
                title="Salvar na fila (enviar depois)"
              >
                +
              </button>
            )}

            {MEDIA_RECORDER_SUPPORTED && (
              <button
                className={'mic-btn' + (voiceActive ? ' mic-btn--active' : '') + (voiceTranscribing ? ' mic-btn--transcribing' : '')}
                onClick={toggleVoice}
                disabled={voiceTranscribing}
                title={voiceActive ? 'Parar e transcrever' : voiceTranscribing ? 'Transcrevendo...' : 'Gravar voz'}
                type="button"
              >
                {voiceTranscribing ? '⏳' : voiceActive ? '⏹' : '🎤'}
              </button>
            )}

            {text.trim().length > 0 && (
              <button
                className={'improve-btn' + (improving ? ' improve-btn--loading' : '')}
                onClick={improvePrompt}
                disabled={improving}
                title="Melhorar prompt com IA (Claude Haiku)"
                type="button"
              >
                {improving ? '⏳' : '✨'}
              </button>
            )}

            <button
              className="send-btn"
              onClick={() => { if (voiceActive) stopVoice(); sendMsg() }}
              disabled={busy}
              title={withShortcut('Enviar', 'send')}
            >
              {busy ? '…' : '↑'}
            </button>
          </div>
        </div>
      </div>

      {(voiceError || improveError) && (
        <div
          className="voice-error"
          onClick={() => { setVoiceError(null); setImproveError(null) }}
          title="Clique para fechar"
        >
          {voiceError || improveError}
          <span className="voice-error-close">✕</span>
        </div>
      )}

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
