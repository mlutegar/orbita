import React, { useRef, useState, useEffect, useLayoutEffect, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { api, T } from '../../api'
import { haptic } from '../../utils/haptics'
import { withShortcut } from '../../hooks/shortcuts'
import { uploadWithProgress, registerUpload, finishUpload } from '../../utils/uploads'
import { Paperclip, ArrowUp, Terminal as TerminalIcon, Sparkles, ListPlus } from 'lucide-react'
import useTabActions from '../../hooks/useTabActions'

// Limites de anexos
const MAX_FILES = 10
const MAX_SIZE = 30 * 1024 * 1024   // 30 MB por arquivo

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
  const { activeKey, tabs, stagedFiles, prefillInput, sseDisconnected, quickPrompts } = state
  const activeTab = activeKey ? tabs[activeKey] : null
  const { openTerminal } = useTabActions()
  const pipeline = activeTab?.pipeline
  const isPipelineKickoff = pipeline?.active && pipeline.stage === 'criando_plano' && !pipeline.kickoffDone

  const [text, setText] = useState('')
  const [slashOpen, setSlashOpen] = useState(false)
  const uploadIdRef = useRef(0)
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

  const autoResize = useCallback(() => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 160) + 'px'
  }, [])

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
    // Prioridade: pending_send (envio que foi interrompido) > draft normal
    const pending = activeKey
      ? (() => { try { return localStorage.getItem(`pending_send_${activeKey}`) } catch { return null } })()
      : null
    if (pending) {
      try { localStorage.removeItem(`pending_send_${activeKey}`) } catch {}
      setText(pending)
      dispatch({ type: 'SET_FLASH', flash: { text: '⚠ Mensagem anterior não foi enviada — restaurada', kind: 'err' } })
    } else {
      const draft = activeKey
        ? (() => { try { return localStorage.getItem(`draft_${activeKey}`) || '' } catch { return '' } })()
        : ''
      if (draft) {
        setText(draft)
      } else {
        // Sem rascunho: restaura template de tarefa da aba, se houver (#3)
        const template = activeKey
          ? (() => { try { return localStorage.getItem(`tab_template_${activeKey}`) || '' } catch { return '' } })()
          : ''
        setText(template)
      }
    }
    setQueue(loadQueue(activeKey))
    prevKeyRef.current = activeKey
    setTimeout(() => autoResize(), 0)
  }, [activeKey]) // eslint-disable-line react-hooks/exhaustive-deps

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
      setTimeout(() => {
        autoResize()
        // Foca e posiciona cursor no fim — essencial no mobile
        const el = textareaRef.current
        if (el) {
          el.focus()
          el.setSelectionRange(prefillInput.length, prefillInput.length)
        }
      }, 50)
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

      // Timeout de segurança: para a gravação automaticamente após 2 minutos
      setTimeout(() => {
        if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
          mediaRecorderRef.current.stop()
          setVoiceActive(false)
        }
      }, 120_000)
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

  // Drena fila automaticamente quando reconecta (#8) e notifica o usuário
  const prevDisconnected = React.useRef(false)
  useEffect(() => {
    const wasDisconnected = prevDisconnected.current
    prevDisconnected.current = sseDisconnected

    // Só age no evento de reconexão (false → true não conta)
    if (!wasDisconnected || sseDisconnected) return

    // Flash de reconexão com contagem da fila
    const qLen = queue.length
    const msg = qLen > 0
      ? `Reconectado ✓ — enviando ${qLen} ${qLen === 1 ? 'mensagem' : 'mensagens'} na fila`
      : 'Reconectado ✓'
    dispatch({ type: 'SET_FLASH', flash: { text: msg, duration: 2500 } })

    // Drena a fila
    if (qLen > 0 && !busy && activeTab) {
      const first = queue[0]
      const next = queue.slice(1)
      setQueue(next)
      saveQueue(activeKey, next)
      api('/api/send', { key: activeKey, text: first })
    }
  }, [sseDisconnected]) // eslint-disable-line react-hooks/exhaustive-deps

  function sendMsg() {
    const t = text.trim()
    if (!t && stagedFiles.length === 0) return
    if (!activeTab) return
    if (busy) { addMsg('sys', '(aguarde a resposta atual desta aba)'); return }
    // Bloqueia envio enquanto algum anexo ainda está subindo
    if (stagedFiles.some(f => f.loading)) { addMsg('sys', '(aguarde o upload dos anexos)'); return }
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
    // Salva backup antes de limpar — recuperável se o envio falhar
    try { localStorage.setItem(`pending_send_${activeKey}`, t || '') } catch {}
    // Limpa rascunho salvo ao enviar
    try { localStorage.removeItem(`draft_${activeKey}`) } catch {}
    setText('')
    setTimeout(() => autoResize(), 0)
    const body = { key: activeKey }
    if (t) body.text = t
    const paths = stagedFiles.map(f => f.path).filter(Boolean)
    if (paths.length) body.file_paths = paths
    stagedFiles.forEach(f => { if (f.previewUrl) URL.revokeObjectURL(f.previewUrl) })
    dispatch({ type: 'CLEAR_STAGED_FILES' })
    if (isPipelineKickoff && t) {
      dispatch({ type: 'PIPELINE_SET_TASK', key: activeKey, task: t })
      dispatch({ type: 'PIPELINE_KICKOFF_DONE', key: activeKey })
    }
    haptic()
    api('/api/send', body)
      .then(r => {
        // Servidor confirmou — remove o backup pendente
        if (r && r.ok) {
          try { localStorage.removeItem(`pending_send_${activeKey}`) } catch {}
        }
      })
      .catch(() => {
        // Falha de rede — restaura o texto no input
        try { localStorage.removeItem(`pending_send_${activeKey}`) } catch {}
        setText(t)
        try { localStorage.setItem(`draft_${activeKey}`, t) } catch {}
        setTimeout(() => autoResize(), 0)
        dispatch({ type: 'SET_FLASH', flash: { text: '⚠ Falha ao enviar — mensagem restaurada', kind: 'err' } })
      })
  }

  function flashErr(msg) {
    dispatch({ type: 'SET_FLASH', flash: { text: msg, kind: 'err' } })
  }

  function startUpload(file, endpoint, blobName) {
    const id = 'up_' + (++uploadIdRef.current)
    const previewUrl = file.type?.startsWith('image/') ? URL.createObjectURL(file) : null
    dispatch({ type: 'ADD_STAGED_FILE', file: {
      id, name: blobName || file.name, size: file.size, type: file.type,
      path: null, loading: true, progress: 0, previewUrl,
    } })
    const fd = new FormData()
    if (blobName) fd.append('file', file, blobName)
    else fd.append('file', file)
    const { promise, abort } = uploadWithProgress(
      endpoint + '?t=' + encodeURIComponent(T), fd,
      (pct) => dispatch({ type: 'UPDATE_STAGED_FILE', id, patch: { progress: pct } })
    )
    registerUpload(id, abort)
    promise
      .then((j) => {
        if (j.ok) {
          dispatch({ type: 'UPDATE_STAGED_FILE', id, patch: { name: j.name || file.name, path: j.path, loading: false, progress: 100 } })
        } else {
          dispatch({ type: 'REMOVE_STAGED_FILE', id })
          flashErr('Erro no upload de ' + (file.name || 'arquivo'))
        }
      })
      .catch((err) => {
        dispatch({ type: 'REMOVE_STAGED_FILE', id })
        if (!err.aborted) flashErr('Falha no upload de ' + (file.name || 'arquivo'))
      })
      .finally(() => { finishUpload(id) })
  }

  function uploadFile(e) {
    const files = Array.from(e.target.files || [])
    e.target.value = ''
    if (!files.length) return
    if (!activeTab) return
    if (busy) { addMsg('sys', '(aguarde a resposta atual desta aba)'); return }

    const existing = stagedFiles
    let slots = MAX_FILES - existing.length
    const seen = new Set(existing.map(f => f.name + '|' + f.size))

    for (const file of files) {
      const dedupKey = file.name + '|' + file.size
      if (seen.has(dedupKey)) { flashErr('Anexo repetido: ' + file.name); continue }
      if (file.size > MAX_SIZE) { flashErr('Arquivo muito grande (máx 30 MB): ' + file.name); continue }
      if (slots <= 0) { flashErr('Máximo de ' + MAX_FILES + ' anexos'); break }
      seen.add(dedupKey)
      slots--
      startUpload(file, '/api/upload')
    }
  }

  const estTokens = text.length > 0 ? Math.max(1, Math.round(text.length / 4)) : 0

  const canEnqueue = text.trim().length > 0

  const canSend = !busy && activeTab?.path

  return (
    <div className="send-wrap" style={{ paddingBottom: 0 }}>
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

      {/* ── Slash commands dropdown ── */}
      {slashOpen && (() => {
        const query = text.slice(1).toLowerCase()
        const allPrompts = (activeTab?.projectQuickPrompts?.length ? activeTab.projectQuickPrompts : quickPrompts) || []
        const filtered = allPrompts.filter(p => !query || p.toLowerCase().includes(query))
        if (!filtered.length) return null
        return (
          <div className="px-3" style={{ maxWidth: 768, margin: '0 auto', width: '100%' }}>
            <div style={{ border: '1px solid rgb(63 63 70)', borderRadius: 10, background: 'rgb(24 24 27)', overflow: 'hidden', marginBottom: 6, maxHeight: 220, overflowY: 'auto' }}>
              <div style={{ padding: '6px 12px 4px', fontSize: 11, color: 'rgb(82 82 91)', borderBottom: '1px solid rgb(39 39 42)', fontWeight: 600 }}>
                / Snippets
              </div>
              {filtered.slice(0, 8).map((p, i) => (
                <button
                  key={i}
                  onMouseDown={e => {
                    e.preventDefault() // não perde foco do textarea
                    setText(p)
                    setSlashOpen(false)
                    setTimeout(() => { autoResize && autoResize() }, 0)
                  }}
                  style={{ display: 'block', width: '100%', textAlign: 'left', background: 'transparent', border: 'none', cursor: 'pointer', padding: '8px 12px', fontSize: 13, color: 'rgb(212 212 216)' }}
                  className="hover:bg-zinc-800 transition-colors focus:outline-none"
                >
                  {p.length > 60 ? p.slice(0, 59) + '…' : p}
                </button>
              ))}
            </div>
          </div>
        )
      })()}

      {/* ── Compositor novo design ── */}
      <div className="px-3 pb-3" style={{ maxWidth: 768, margin: '0 auto', width: '100%' }}>
        <div
          className="rounded-xl px-3 py-2 transition-colors"
          style={{
            border: '1px solid rgb(63 63 70)',
            background: 'rgb(24 24 27)',
          }}
          onFocus={e => e.currentTarget.style.borderColor = 'rgb(82 82 91)'}
          onBlur={e => e.currentTarget.style.borderColor = 'rgb(63 63 70)'}
        >
          {/* Textarea */}
          <div style={{ position: 'relative' }}>
            <textarea
              ref={textareaRef}
              id="entry"
              rows={2}
              autoComplete="off"
              value={text}
              onFocus={onInputFocus}
              onChange={e => {
                const val = e.target.value
                if (voiceActive) textBeforeVoice.current = val
                setText(val)
                autoResize()
                // Slash command: abre dropdown quando texto começa com /
                setSlashOpen(val.startsWith('/') && val.length >= 1)
              }}
              onKeyDown={e => {
                if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                  e.preventDefault()
                  if (voiceActive) stopVoice()
                  sendMsg()
                }
              }}
              style={{
                width: '100%',
                resize: 'none',
                background: 'transparent',
                border: 'none',
                outline: 'none',
                fontSize: 14,
                lineHeight: 1.6,
                color: 'rgb(228 228 231)',
                fontFamily: 'inherit',
                padding: 0,
                maxHeight: 160,
                overflowY: 'auto',
              }}
              placeholder={
                isPipelineKickoff ? '🏭 Descreva o que você quer implementar...'
                  : voiceActive ? '🎤 gravando...'
                  : voiceTranscribing ? '⏳ transcrevendo...'
                  : busy ? 'escreva para enfileirar...'
                  : 'Pergunte alguma coisa'
              }
            />
          </div>

          {/* Linha de ações */}
          <div className="flex items-center gap-2 pt-1">
            {/* Anexar arquivo */}
            <button
              title="Anexar arquivo (ou Ctrl+V para colar imagem)"
              onClick={() => fileInputRef.current && fileInputRef.current.click()}
              style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'rgb(113 113 122)', padding: '3px', display: 'flex', alignItems: 'center' }}
              className="hover:text-zinc-300 transition-colors focus:outline-none"
            >
              {stagedFiles.some(f => f.loading) ? <span style={{ fontSize: 15 }}>⏳</span> : <Paperclip size={16} />}
            </button>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".pdf,.png,.jpg,.jpeg,.gif,.webp,.bmp,.md,.txt,.csv,.json,.py,.js,.ts,.html,.css"
              style={{ display: 'none' }}
              onChange={uploadFile}
            />

            {/* Abrir terminal */}
            <button
              onClick={() => openTerminal(activeKey)}
              title="Abrir terminal do projeto"
              disabled={!activeKey}
              className="hover:text-zinc-300 transition-colors focus:outline-none"
              style={{ background: 'transparent', border: 'none', cursor: activeKey ? 'pointer' : 'default', color: 'rgb(113 113 122)', padding: '3px', display: 'flex', alignItems: 'center', opacity: activeKey ? 1 : 0.4 }}
            >
              <TerminalIcon size={16} />
            </button>

            {/* Enfileirar prompt */}
            {canEnqueue && (
              <button
                onClick={enqueue}
                title="Enfileirar (enviar depois)"
                className="hover:text-zinc-300 transition-colors focus:outline-none"
                style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'rgb(113 113 122)', padding: '3px', display: 'flex', alignItems: 'center' }}
              >
                <ListPlus size={16} />
              </button>
            )}

            {/* Voz */}
            {MEDIA_RECORDER_SUPPORTED && (
              <button
                onClick={toggleVoice}
                disabled={voiceTranscribing}
                title={voiceActive ? 'Parar e transcrever' : voiceTranscribing ? 'Transcrevendo...' : 'Gravar voz'}
                type="button"
                className="hover:text-zinc-300 transition-colors focus:outline-none"
                style={{
                  background: 'transparent', border: 'none', cursor: 'pointer', padding: '3px', fontSize: 14,
                  color: voiceActive ? 'rgb(52 211 153)' : 'rgb(113 113 122)',
                }}
              >
                {voiceTranscribing ? '⏳' : voiceActive ? '⏹' : '🎤'}
              </button>
            )}

            {/* Melhorar prompt */}
            {text.trim().length > 0 && (
              <button
                onClick={improvePrompt}
                disabled={improving}
                title="Melhorar prompt com IA"
                type="button"
                className="hover:text-zinc-300 transition-colors focus:outline-none"
                style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'rgb(113 113 122)', padding: '3px', fontSize: 14 }}
              >
                {improving ? '⏳' : <Sparkles size={16} />}
              </button>
            )}

            {/* Estimativa de tokens */}
            {estTokens > 0 && (
              <span style={{ fontSize: 11, color: 'rgb(82 82 91)', marginLeft: 4 }}>
                ~{estTokens.toLocaleString()} tok
              </span>
            )}

            <div style={{ flex: 1 }} />

            {/* Botão enviar */}
            <button
              onClick={() => { if (voiceActive) stopVoice(); sendMsg() }}
              disabled={!canSend && !busy}
              title={!activeTab?.path ? 'Aguardando aba carregar...' : withShortcut('Enviar', 'send')}
              className="flex items-center justify-center rounded-lg transition-colors focus:outline-none focus-visible:ring-1 focus-visible:ring-zinc-400"
              style={{
                width: 30, height: 30, flexShrink: 0, border: 'none', cursor: text.trim() ? 'pointer' : 'default',
                background: text.trim() ? 'rgb(234 88 12)' : 'rgb(39 39 42)',
                color: text.trim() ? 'white' : 'rgb(113 113 122)',
              }}
            >
              {busy ? <span style={{ fontSize: 14 }}>…</span> : !activeTab?.path ? <span style={{ fontSize: 12 }}>⏳</span> : <ArrowUp size={15} />}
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
    </div>
  )
}
