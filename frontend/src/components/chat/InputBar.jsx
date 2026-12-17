import React, { useRef, useState, useEffect, useLayoutEffect, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { api, T } from '../../api'
import { haptic } from '../../utils/haptics'
import { newMsgId, setMsgState } from '../../utils/msgStates'
import { withShortcut } from '../../hooks/shortcuts'
import { uploadWithProgress, registerUpload, finishUpload } from '../../utils/uploads'
import { Paperclip, ArrowUp, Terminal as TerminalIcon, Sparkles, ListPlus, Maximize2, Minimize2 } from 'lucide-react'
import useTabActions from '../../hooks/useTabActions'
import Icon from '../Icon'
import QpIcon from '../QpIcon'
import useIsMobile from '../../hooks/useIsMobile'
import { visibleCards, filterCards } from '../../utils/quickPrompts'

// Limites de anexos
const MAX_FILES = 10
const MAX_SIZE = 30 * 1024 * 1024   // 30 MB por arquivo

// ── Helpers de fila por aba ────────────────────────────────────────────────
// A fila agora vive no SERVIDOR (sincroniza entre dispositivos — BUG 2). O
// localStorage só é usado como fallback offline e para a migração inicial.
function loadLocalQueue(key) {
  if (!key) return []
  try { return JSON.parse(localStorage.getItem(`queue_${key}`) || '[]') } catch { return [] }
}
function pushLocalQueue(key, text) {
  if (!key) return
  try {
    const arr = loadLocalQueue(key)
    arr.push(text)
    localStorage.setItem(`queue_${key}`, JSON.stringify(arr))
  } catch {}
}
function clearLocalQueue(key) {
  if (!key) return
  try { localStorage.removeItem(`queue_${key}`) } catch {}
}

// ── Detecta suporte a MediaRecorder (gravação de áudio) ───────────────────
const MEDIA_RECORDER_SUPPORTED = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder)

export default function InputBar() {
  const { state, dispatch } = useApp()
  const isMobile = useIsMobile()
  const { activeKey, tabs, stagedFiles, prefillInput, sseDisconnected, quickPrompts, focusMode, tabServerDrafts, contexts = { global: [], projects: {}, sessions: {} }, backend } = state
  const activeTab = activeKey ? tabs[activeKey] : null
  const { openTerminal } = useTabActions()
  const pipeline = activeTab?.pipeline
  const isPipelineKickoff = pipeline?.active && pipeline.stage === 'criando_plano' && !pipeline.kickoffDone

  // ── Contextos ativos para a aba atual ─────────────────────────────────────
  const activeContexts = (() => {
    if (!activeKey || !activeTab) return []
    const tabPathNorm = (activeTab.path || '').toLowerCase().replace(/\//g, '\\')
    const projectEntry = Object.entries(contexts.projects || {}).find(([np]) => np.toLowerCase() === tabPathNorm)
    const provider = activeTab.backend || backend || 'claude'
    const modelOk = c => {
      const mf = c.model_filter || 'all'
      if (mf === 'all') return true
      if (mf === 'gemini' && provider === 'antigravity') return true
      if (mf === provider) return true
      return false
    }
    const all = [
      ...(contexts.global || []).filter(c => c.enabled && modelOk(c)).map(c => ({ ...c, _scope: 'global' })),
      ...(projectEntry ? projectEntry[1].filter(c => c.enabled && modelOk(c)).map(c => ({ ...c, _scope: 'projeto' })) : []),
      ...((contexts.sessions || {})[activeKey] || []).filter(c => c.enabled && modelOk(c)).map(c => ({ ...c, _scope: 'sessão' })),
    ]
    return all
  })()

  const [text, setText] = useState('')
  const [slashOpen, setSlashOpen] = useState(false)
  const uploadIdRef = useRef(0)
  // Fila vem do servidor (sync entre dispositivos). Itens: {id, text, ...}
  const queue = activeTab?.queue || []
  const queueHeld = activeTab?.queueHeld || null     // P1.2: fila retida após recuperação (nada roda sozinho)
  // ── Voz (MediaRecorder → Whisper) ────────────────────────────────────────
  const [voiceActive, setVoiceActive]       = useState(false)
  const [voiceTranscribing, setVoiceTranscribing] = useState(false)
  // ── Slash dropdown: índice selecionado pelo teclado ───────────────────────
  const [slashIndex, setSlashIndex] = useState(-1)
  const mediaRecorderRef = useRef(null)
  const audioChunksRef   = useRef([])
  const textBeforeVoice  = useRef(null)
  // ── Melhorar prompt ───────────────────────────────────────────────────────
  const [improving, setImproving] = useState(false)
  // ── Erro unificado (voz + improve prompt) ─────────────────────────────────
  const [inputError, setInputError] = useState(null)
  const showError = (msg) => {
    setInputError(msg)
    setTimeout(() => setInputError(null), 5000)
  }
  const fileInputRef = useRef(null)
  const textareaRef = useRef(null)
  // ── Sync de rascunho entre dispositivos ──────────────────────────────────────
  const draftSyncTimerRef = useRef(null)       // debounce timer para POST /api/draft
  const lastServerDraftRef = useRef('')        // último valor recebido do servidor (para evitar loop)
  // P1.4: rascunhos que ESTA janela enviou (o servidor devolve o eco por SSE) e rascunho alheio recebido.
  // Duas janelas/aparelhos na mesma conversa: campo vazio adota o do servidor; campo com texto NUNCA é sobrescrito,
  // mostra o aviso "Outro dispositivo tem um rascunho diferente" com "Carregar".
  const sentDraftsRef = useRef([])
  const [incomingDraft, setIncomingDraft] = useState('')
  const rememberSent = useCallback(v => {
    const a = sentDraftsRef.current
    a.push(v)
    if (a.length > 30) a.shift()
  }, [])

  // ── Rascunho por aba ────────────────────────────────────────────────────────
  const prevKeyRef = useRef(activeKey)

  const autoResize = useCallback(() => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 160) + 'px'
  }, [])

  // Brain-P2: o Brain Connect insere um prompt importado como RASCUNHO (nunca envia). Não sobrescreve: acrescenta ao que já existe.
  useEffect(() => {
    const SEP = String.fromCharCode(10, 10)
    function onInsert(e) {
      const { key, text: add } = e.detail || {}
      if (!key || !add) return
      if (key === activeKey) {
        setText(prev => (prev.trim() ? prev.replace(/\s+$/, '') + SEP + add : add))
        setTimeout(() => { autoResize(); textareaRef.current?.focus() }, 0)
        return
      }
      // Outra sessão: grava no rascunho dela (local + servidor); ao trocar para a aba o rascunho é restaurado.
      let prev = ''
      try { prev = localStorage.getItem(`draft_${key}`) || '' } catch {}
      if (!prev && tabServerDrafts) prev = tabServerDrafts[key] || ''
      const merged = prev.trim() ? prev.replace(/\s+$/, '') + SEP + add : add
      try { localStorage.setItem(`draft_${key}`, merged) } catch {}
      rememberSent(merged)
      api('/api/draft', { key, text: merged })
      dispatch({ type: 'SET_TAB_DRAFT', key, hasDraft: true })
    }
    window.addEventListener('orbita-draft-insert', onInsert)
    return () => window.removeEventListener('orbita-draft-insert', onInsert)
  }, [activeKey, autoResize, tabServerDrafts, dispatch])

  useEffect(() => {
    const prevKey = prevKeyRef.current
    if (prevKey === activeKey) return
    setIncomingDraft('')   // P1.4: aviso de rascunho alheio é por conversa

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
    // Prioridade: pending_send > draft local > draft do servidor > template
    const pending = activeKey
      ? (() => { try { return localStorage.getItem(`pending_send_${activeKey}`) } catch { return null } })()
      : null
    if (pending) {
      try { localStorage.removeItem(`pending_send_${activeKey}`) } catch {}
      setText(pending)
      dispatch({ type: 'SET_FLASH', flash: { text: 'Mensagem anterior não foi enviada — restaurada', kind: 'err' } })
    } else {
      const localDraft = activeKey
        ? (() => { try { return localStorage.getItem(`draft_${activeKey}`) || '' } catch { return '' } })()
        : ''
      const serverDraft = (tabServerDrafts && activeKey) ? (tabServerDrafts[activeKey] || '') : ''
      // Prefere o local (mais recente neste dispositivo), com fallback pro servidor
      const draft = localDraft || serverDraft
      if (draft) {
        setText(draft)
        lastServerDraftRef.current = serverDraft
      } else {
        // Sem rascunho: restaura template de tarefa da aba, se houver (#3)
        const template = activeKey
          ? (() => { try { return localStorage.getItem(`tab_template_${activeKey}`) || '' } catch { return '' } })()
          : ''
        setText(template)
        lastServerDraftRef.current = ''
      }
    }
    prevKeyRef.current = activeKey
    setTimeout(() => autoResize(), 0)
  }, [activeKey]) // eslint-disable-line react-hooks/exhaustive-deps

  // Migração/sync: sobe itens do localStorage (migração inicial + fila offline)
  // para o servidor quando online e limpa a cópia local. (BUG 2)
  useEffect(() => {
    if (!activeKey || sseDisconnected) return
    const local = loadLocalQueue(activeKey)
    if (!local.length) return
    api('/api/queue/migrate', { key: activeKey, items: local, device: navigator.userAgent.slice(0, 40) })
      .then(() => clearLocalQueue(activeKey))
      .catch(() => {})
  }, [activeKey, sseDisconnected])

  // ── Recebe rascunho do servidor em tempo real (outro dispositivo está digitando) ──
  useEffect(() => {
    if (!activeKey) return
    const serverDraft = (tabServerDrafts && tabServerDrafts[activeKey]) || ''
    if (serverDraft === lastServerDraftRef.current) return  // sem mudança real
    lastServerDraftRef.current = serverDraft
    // Só preenche se o campo local estiver vazio (não interrompe quem está digitando)
    if (!text) {
      setText(serverDraft)
      setIncomingDraft('')
      setTimeout(() => autoResize(), 0)
    } else if (serverDraft && serverDraft !== text && !sentDraftsRef.current.includes(serverDraft)) {
      setIncomingDraft(serverDraft)      // veio de OUTRA janela/aparelho (não é o eco do que eu mesmo enviei)
    } else {
      setIncomingDraft('')
    }
  }, [tabServerDrafts, activeKey]) // eslint-disable-line react-hooks/exhaustive-deps

  // P55: aba nova (sem mensagens) no PC: caixa de texto já focada. No celular não abre o teclado sozinho.
  const emptyTab = !!activeTab && (activeTab.items || []).length === 0
  useEffect(() => {
    if (!emptyTab || isMobile || state.screen !== 'chat') return
    const id = setTimeout(() => textareaRef.current?.focus({ preventScroll: true }), 80)
    return () => clearTimeout(id)
  }, [emptyTab, isMobile, activeKey, state.screen])

  // Ao focar (teclado abrindo no celular), garante que o campo suba pra logo
  // acima do teclado depois da animação do teclado.
  const onInputFocus = useCallback(() => {
    setTimeout(() => {
      textareaRef.current?.scrollIntoView({ block: 'end', behavior: 'smooth' })
    }, 300)
  }, [])

  // P44: Quick Prompt com ação "inserir na caixa": acrescenta ao texto atual (ou preenche se vazio)
  useEffect(() => {
    function onInsert(e) {
      const add = e.detail?.text || ''
      if (!add) return
      setText(prev => (prev.trim() ? prev.replace(/\s+$/, '') + '\n\n' + add : add))
      setTimeout(() => {
        autoResize()
        const el = textareaRef.current
        if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length) }
      }, 50)
    }
    window.addEventListener('orbita:insert-text', onInsert)
    return () => window.removeEventListener('orbita:insert-text', onInsert)
  }, [autoResize])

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
        showError(j.error || 'Erro na transcrição')
      }
    } catch (err) {
      showError('Falha na transcrição: ' + err.message)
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

    if (!MEDIA_RECORDER_SUPPORTED && window.__orbitaApp) {
      if (window.confirm('Esta janela do Órbita não suporta gravação de áudio.\n\nAbrir o Órbita no navegador?')) {
        window.__orbitaOpenInBrowser?.()
      }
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
      if (window.__orbitaApp) {
        // Janela do app instalado (WebView): sem permissão/microfone, oferece o navegador.
        setVoiceError(null)
        if (window.confirm('Microfone indisponível nesta janela do Órbita (' + (err.name || 'erro') + ').\n\nAbrir o Órbita no navegador para gravar áudio?')) {
          window.__orbitaOpenInBrowser?.()
        }
      } else if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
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
        showError(j.error || 'Erro ao melhorar prompt')
      }
    } catch (err) {
      showError('Falha na conexão: ' + err.message)
    } finally {
      setImproving(false)
    }
  }

  const busy = activeTab?.busy || false

  // ── Fila de prompts (servidor, sincronizada entre dispositivos — BUG 2) ─────
  function enqueue() {
    const t = text.trim()
    if (!t && stagedFiles.length === 0) return
    // Anexos já enviados ao servidor entram na fila por referência. (#9)
    const atts = stagedFiles
      .filter(f => f.path && !f.failed)
      .map(f => ({ path: f.path, name: f.name, mode: f.mode === 'text' ? 'text' : 'file' }))
    if (sseDisconnected) {
      // Offline: guarda localmente; sobe ao reconectar (effect de migração).
      pushLocalQueue(activeKey, t)
      dispatch({ type: 'SET_FLASH', flash: { text: 'Sem conexão — item salvo localmente (sincroniza ao reconectar)', kind: 'err', duration: 3500 } })
    } else {
      api('/api/queue/add', { key: activeKey, text: t, attachments: atts, device: navigator.userAgent.slice(0, 40) }).catch(() => {})
      if (atts.length) { stagedFiles.forEach(f => { if (f.previewUrl) URL.revokeObjectURL(f.previewUrl) }); dispatch({ type: 'CLEAR_STAGED_FILES' }) }
    }
    setText('')
    setTimeout(() => autoResize(), 0)
  }

  // Enviar a fila inteira (em ordem, respeitando o busy) e pausar/retomar. (#8)
  const [queuePaused, setQueuePaused] = useState(false)
  const autoDrainRef = useRef(false)
  function sendWholeQueue() {
    if (!activeKey || queuePaused || queueHeld) return
    autoDrainRef.current = true
    if (!busy) {
      const first = queue[0]
      if (first?.id) api('/api/queue/send', { key: activeKey, id: first.id }).catch(() => {})
    }
  }
  // Drena o próximo item quando a aba fica ociosa (só após "enviar fila inteira").
  useEffect(() => {
    if (queue.length === 0) { autoDrainRef.current = false; return }
    if (queuePaused || queueHeld || busy || !activeKey || !autoDrainRef.current) return
    const first = queue[0]
    if (first?.id) api('/api/queue/send', { key: activeKey, id: first.id }).catch(() => {})
  }, [busy, queuePaused, activeKey, queue.length]) // eslint-disable-line react-hooks/exhaustive-deps

  function dequeue(idx) {
    // Preenche o input com o item e o remove da fila do servidor.
    const item = queue[idx]
    if (!item) return
    setText(item.text)
    if (item.id) api('/api/queue/remove', { key: activeKey, id: item.id }).catch(() => {})
    setTimeout(() => { autoResize(); textareaRef.current?.focus() }, 0)
  }

  function releaseHold(action) {
    api('/api/queue/hold', { key: activeKey, action }, { noRetry: true }).catch(() => {})
  }
  function editQueued(idx) {
    const item = queue[idx]
    if (!item?.id) return
    const next = window.prompt('Editar mensagem ainda não executada:', item.text)
    if (next && next.trim() && next.trim() !== item.text) {
      api('/api/queue/edit', { key: activeKey, id: item.id, text: next.trim() }, { noRetry: true }).catch(() => {})
    }
  }

  function removeFromQueue(idx) {
    const item = queue[idx]
    if (item?.id) api('/api/queue/remove', { key: activeKey, id: item.id }).catch(() => {})
  }

  function moveQueue(from, to) {
    if (to < 0 || to >= queue.length) return
    const next = [...queue]
    const [item] = next.splice(from, 1)
    next.splice(to, 0, item)
    api('/api/queue/reorder', { key: activeKey, order: next.map(x => x.id), base_version: activeTab?.queueVersion || 0 }, { noRetry: true }).catch(() => {})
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
      ? `Reconectado — enviando ${qLen} ${qLen === 1 ? 'mensagem' : 'mensagens'} na fila`
      : 'Reconectado'
    dispatch({ type: 'SET_FLASH', flash: { text: msg, duration: 2500 } })

    // Drena a fila via envio ATÔMICO no servidor (evita envio duplo entre dispositivos).
    if (qLen > 0 && !busy && activeTab && !queueHeld) {
      const first = queue[0]
      if (first?.id) api('/api/queue/send', { key: activeKey, id: first.id }).catch(() => {})
    }
  }, [sseDisconnected]) // eslint-disable-line react-hooks/exhaustive-deps

  function sendMsg() {
    const t = text.trim()
    if (!t && stagedFiles.length === 0) return
    if (!activeTab) return
    if (busy) { addMsg('sys', '(aguarde a resposta atual desta aba)'); return }
    // Bloqueia envio enquanto algum anexo ainda está subindo
    if (stagedFiles.some(f => f.loading)) { addMsg('sys', '(aguarde o upload dos anexos)'); return }
    // Se desconectado, enfileira localmente (sobe ao reconectar) (#8 / BUG 2)
    if (sseDisconnected) {
      if (t) {
        pushLocalQueue(activeKey, t)
        setText('')
        setTimeout(() => autoResize(), 0)
        addMsg('sys', 'Sem conexão — mensagem na fila (será enviada ao reconectar)')
      }
      return
    }
    // Salva backup antes de limpar — recuperável se o envio falhar
    try { localStorage.setItem(`pending_send_${activeKey}`, t || '') } catch {}
    // Limpa rascunho salvo ao enviar (local + servidor)
    try { localStorage.removeItem(`draft_${activeKey}`) } catch {}
    if (draftSyncTimerRef.current) clearTimeout(draftSyncTimerRef.current)
    api('/api/draft', { key: activeKey, text: '' })
    lastServerDraftRef.current = ''
    setText('')
    setTimeout(() => autoResize(), 0)
    const body = { key: activeKey }
    if (t) body.text = t
    // Novo formato: cada anexo com caminho, nome e modo (file | text).
    const atts = stagedFiles
      .filter(f => f.path)
      .map(f => ({ path: f.path, name: f.name, mode: f.mode === 'text' ? 'text' : 'file' }))
    if (atts.length) body.attachments = atts
    stagedFiles.forEach(f => { if (f.previewUrl) URL.revokeObjectURL(f.previewUrl) })
    dispatch({ type: 'CLEAR_STAGED_FILES' })
    if (isPipelineKickoff && t) {
      dispatch({ type: 'PIPELINE_SET_TASK', key: activeKey, task: t })
      dispatch({ type: 'PIPELINE_KICKOFF_DONE', key: activeKey })
    }
    haptic()
    // Órbita P1.1: msg_id estável (o retry HTTP do api() reaproveita o mesmo id -> o backend não duplica).
    const msgId = newMsgId()
    const sendKey = activeKey
    body.msg_id = msgId
    setMsgState(msgId, sendKey, 'sending')
    const restore = (why) => {
      try { localStorage.removeItem(`pending_send_${sendKey}`) } catch {}
      setText(t)
      try { localStorage.setItem(`draft_${sendKey}`, t) } catch {}
      setTimeout(() => autoResize(), 0)
      dispatch({ type: 'SET_FLASH', flash: { text: why, kind: 'err' } })
    }
    api('/api/send', body)
      .then(async r => {
        let j = null
        try { j = await r.json() } catch { j = null }
        if (r.ok && j && j.ok) {
          // Só agora o Órbita CONFIRMOU o recebimento.
          try { localStorage.removeItem(`pending_send_${sendKey}`) } catch {}
          setMsgState(msgId, sendKey, j.state || 'received')
          return
        }
        // Recusada pelo backend (sessão inexistente, vazia...): nunca parece enviada; texto volta ao campo.
        setMsgState(msgId, sendKey, 'failed', (j && j.error) || 'recusada')
        restore((j && j.error) || 'O Órbita recusou a mensagem — ela NÃO foi enviada (texto restaurado).')
      })
      .catch(() => {
        // Sem resposta: o backend pode ter recebido. NÃO reenviamos sozinhos; a faixa mostra o estado real
        // e a reconexão consulta /api/runs. O texto fica no rascunho para o usuário decidir.
        setMsgState(msgId, sendKey, 'disconnected', 'sem resposta')
        try { localStorage.setItem(`draft_${sendKey}`, t) } catch {}
        dispatch({ type: 'SET_FLASH', flash: { text: 'Sem resposta do Órbita — verificando se a mensagem chegou…', kind: 'err' } })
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
      path: null, loading: true, progress: 0, previewUrl, mode: 'file',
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
          // Mantém o chip marcado como falho em vez de sumir silenciosamente (#3)
          dispatch({ type: 'UPDATE_STAGED_FILE', id, patch: { loading: false, failed: true, error: j.error || 'erro no upload' } })
          flashErr(j.error || ('Erro no upload de ' + (file.name || 'arquivo')))
        }
      })
      .catch((err) => {
        if (err.aborted) { dispatch({ type: 'REMOVE_STAGED_FILE', id }); return }
        dispatch({ type: 'UPDATE_STAGED_FILE', id, patch: { loading: false, failed: true, error: 'falha de rede' } })
        flashErr('Falha no upload de ' + (file.name || 'arquivo'))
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

  // Estimativa mais precisa: conta palavras × 1.3 (melhor que length/4)
  const estTokens = text.trim().length > 0
    ? Math.max(1, Math.round(text.trim().split(/\s+/).length * 1.3))
    : 0

  const canEnqueue = text.trim().length > 0

  const canSend = !busy && activeTab?.path

  // ── Drag & drop de arquivos ────────────────────────────────────────────────
  const [dragOver, setDragOver] = useState(false)

  function handleDragOver(e) {
    e.preventDefault()
    if (!activeTab) return
    setDragOver(true)
  }
  function handleDragLeave(e) {
    // Só remove o highlight quando realmente sair do elemento (não de filho)
    if (!e.currentTarget.contains(e.relatedTarget)) setDragOver(false)
  }
  function handleDrop(e) {
    e.preventDefault()
    setDragOver(false)
    if (!activeTab || busy) return
    const files = Array.from(e.dataTransfer.files || [])
    if (!files.length) return
    const existing = stagedFiles
    let slots = MAX_FILES - existing.length
    const seen = new Set(existing.map(f => f.name + '|' + f.size))
    for (const file of files) {
      const key = file.name + '|' + file.size
      if (seen.has(key)) { flashErr('Anexo repetido: ' + file.name); continue }
      if (file.size > MAX_SIZE) { flashErr('Arquivo muito grande (máx 30 MB): ' + file.name); continue }
      if (slots <= 0) { flashErr('Máximo de ' + MAX_FILES + ' anexos'); break }
      seen.add(key)
      slots--
      startUpload(file, '/api/upload')
    }
  }

  // ── Detecta URL colada no textarea e oferece fetch ─────────────────────────
  const [urlFetching, setUrlFetching] = useState(false)
  const [pendingUrl, setPendingUrl] = useState(null)

  async function fetchUrl(url) {
    if (urlFetching) return
    setUrlFetching(true)
    setPendingUrl(null)
    try {
      const r = await fetch('/api/fetch_url?t=' + encodeURIComponent(T), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url }),
      })
      const j = await r.json()
      if (j.ok) {
        dispatch({ type: 'ADD_STAGED_FILE', file: {
          id: 'url_' + Date.now(), name: j.name, size: 0, type: 'text/plain',
          path: j.path, loading: false, progress: 100, previewUrl: null,
        } })
        dispatch({ type: 'SET_FLASH', flash: { text: 'URL anexada como texto', kind: 'ok' } })
      } else {
        flashErr(j.error || 'Erro ao buscar URL')
      }
    } catch (err) {
      flashErr('Falha ao buscar URL: ' + err.message)
    } finally {
      setUrlFetching(false)
    }
  }

  return (
    <div
      className="send-wrap"
      style={{ paddingBottom: 0, position: 'relative', ...(dragOver ? { outline: '2px dashed rgb(34 197 94)', outlineOffset: -2, borderRadius: 8 } : {}) }}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
    >
      {dragOver && (
        <div style={{ position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'rgba(0,0,0,0.6)', borderRadius: 8, zIndex: 10, pointerEvents: 'none' }}>
          <span style={{ fontSize: 28 }}><Icon name="clip" /></span>
          <span style={{ color: 'white', marginLeft: 8, fontWeight: 600, fontSize: 15 }}>Solte para anexar</span>
        </div>
      )}
      {/* ── Fila de prompts ── */}
      {queue.length > 0 && (
        <div className="prompt-queue">
          <span className="prompt-queue-label">Fila</span>
          {queueHeld && (
            <div className="queue-hold" role="alert" data-testid="queue-hold">
              <b>Fila retida:</b> {queueHeld.reason || 'houve uma recuperação'}. As {queue.length} mensagem(ns) NÃO serão enviadas sozinhas,
              porque o resultado da execução anterior é desconhecido. Confira o projeto e decida.
              <span className="queue-hold-actions">
                <button className="st-btn st-btn--sm st-btn--primary" data-testid="queue-hold-continue" onClick={() => releaseHold('continue')}>Continuar fila</button>
                <button className="st-btn st-btn--sm st-btn--danger" data-testid="queue-hold-discard" onClick={() => { if (window.confirm('Descartar as mensagens pendentes?')) releaseHold('discard') }}>Descartar fila</button>
              </span>
            </div>
          )}
          {queue.length > 0 && (
            <>
              <button
                className="prompt-queue-use"
                onClick={sendWholeQueue}
                disabled={queuePaused}
                title="Enviar todos os itens em ordem (respeita a resposta atual)"
                style={{ fontSize: 10, padding: '0 6px' }}
              ><Icon name="play" /> enviar tudo</button>
              <button
                className="prompt-queue-use"
                onClick={() => setQueuePaused(p => !p)}
                title={queuePaused ? 'Retomar envio automático da fila' : 'Pausar envio automático da fila'}
                style={{ fontSize: 10, padding: '0 6px' }}
              >{queuePaused ? <><Icon name="play" />{" retomar"}</> : <><Icon name="pause" />{" pausar"}</>}</button>
            </>
          )}
          {queue.map((item, i) => (
            <div key={item.id || i} className="prompt-queue-chip" title={item.text}>
              {/* Botões de reordenação ↑↓ */}
              {queue.length > 1 && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 0 }}>
                  <button
                    className="prompt-queue-remove"
                    onClick={() => moveQueue(i, i - 1)}
                    disabled={i === 0}
                    title="Mover para cima"
                    style={{ fontSize: 9, padding: '0 2px', opacity: i === 0 ? 0.3 : 1, lineHeight: 1 }}
                  ><Icon name="chevron-up" /></button>
                  <button
                    className="prompt-queue-remove"
                    onClick={() => moveQueue(i, i + 1)}
                    disabled={i === queue.length - 1}
                    title="Mover para baixo"
                    style={{ fontSize: 9, padding: '0 2px', opacity: i === queue.length - 1 ? 0.3 : 1, lineHeight: 1 }}
                  ><Icon name="chevron-down" /></button>
                </div>
              )}
              <button className="prompt-queue-use" onClick={() => dequeue(i)}>
                <span className="prompt-queue-text">{item.text}</span>
              </button>
              <button className="prompt-queue-remove" onClick={() => editQueued(i)} title="Editar (ainda não executada)" data-testid="queue-edit">✎</button>
              <button className="prompt-queue-remove" onClick={() => removeFromQueue(i)} title="Cancelar esta mensagem">×</button>
            </div>
          ))}
        </div>
      )}

      {/* ── Slash commands dropdown ── */}
      {slashOpen && (() => {
        const query = text.slice(1).toLowerCase()
        const filtered = filterCards(visibleCards(quickPrompts, { isMobile: isMobile, path: activeTab?.path }), query).slice(0, 8)
        if (!filtered.length) return null
        return (
          <div className="px-3" style={{ maxWidth: 768, margin: '0 auto', width: '100%' }}>
            <div style={{ border: '1px solid var(--z700)', borderRadius: 10, background: 'var(--z900)', overflow: 'hidden', marginBottom: 6, maxHeight: 220, overflowY: 'auto' }}>
              <div style={{ padding: '6px 12px 4px', fontSize: 11, color: 'var(--z600)', borderBottom: '1px solid var(--z800)', fontWeight: 600 }}>
                / Snippets <span style={{ fontWeight: 400 }}>— ↑↓ navegar · Enter selecionar · Esc fechar</span>
              </div>
              {filtered.map((p, i) => (
                <button
                  key={i}
                  data-slash-idx={i}
                  onMouseDown={e => {
                    e.preventDefault() // não perde foco do textarea
                    setText(p.text || '')
                    setSlashOpen(false)
                    setSlashIndex(-1)
                    setTimeout(() => { autoResize && autoResize() }, 0)
                  }}
                  onMouseEnter={() => setSlashIndex(i)}
                  style={{
                    display: 'block', width: '100%', textAlign: 'left', border: 'none', cursor: 'pointer',
                    padding: '8px 12px', fontSize: 13, color: 'var(--z300)',
                    background: i === slashIndex ? 'var(--z800)' : 'transparent',
                  }}
                  className="transition-colors focus:outline-none"
                >
                  <QpIcon name={p.icon} size="sm" /> {p.name}<span style={{ color: 'var(--z600)', marginLeft: 8, fontSize: 11 }}>{(p.text || '').replace(/\s+/g, ' ').slice(0, 50)}</span>
                </button>
              ))}
            </div>
          </div>
        )
      })()}

      {/* ── Compositor novo design ── */}
      <div className="px-3 pb-3" style={{ maxWidth: 768, margin: '0 auto', width: '100%' }}>
        <div
          className="rounded-xl px-3 transition-colors composer-box"
          style={{
            border: '1px solid var(--z700)',
            background: 'var(--z900)',
          }}
          onFocus={e => e.currentTarget.style.borderColor = 'var(--z600)'}
          onBlur={e => e.currentTarget.style.borderColor = 'var(--z700)'}
        >
          {/* Banner: rascunho de outro dispositivo disponível */}
          {(() => {
            const serverDraft = (tabServerDrafts && activeKey) ? (tabServerDrafts[activeKey] || '') : ''
            const showConflict = incomingDraft && text && incomingDraft !== text && serverDraft === incomingDraft
            if (!showConflict) return null
            return (
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '4px 4px 6px', fontSize: 12, color: 'var(--z400)' }}>
                <span><Icon name="edit" /> Outro dispositivo tem um rascunho diferente</span>
                <button
                  onClick={() => {
                    setText(serverDraft)
                    setIncomingDraft('')
                    lastServerDraftRef.current = serverDraft
                    setTimeout(() => autoResize(), 0)
                  }}
                  style={{ background: 'var(--z700)', color: 'var(--z200)', border: 'none', borderRadius: 6, padding: '2px 8px', cursor: 'pointer', fontWeight: 600, fontSize: 12 }}
                >
                  <Icon name="undo" /> Carregar
                </button>
              </div>
            )
          })()}

          {/* Banner: URL detectada — oferecer fetch */}
          {pendingUrl && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '4px 4px 6px', fontSize: 12, color: 'var(--z400)' }}>
              <span><Icon name="globe" /> URL detectada — anexar como texto?</span>
              <button
                onClick={() => fetchUrl(pendingUrl)}
                disabled={urlFetching}
                style={{ background: 'var(--green, rgb(34 197 94))', color: '#000', border: 'none', borderRadius: 6, padding: '2px 8px', cursor: 'pointer', fontWeight: 600, fontSize: 12 }}
              >
                {urlFetching ? <Icon name="working" /> : '+ Anexar'}
              </button>
              <button
                onClick={() => setPendingUrl(null)}
                style={{ background: 'transparent', border: 'none', color: 'var(--z500)', cursor: 'pointer', padding: '2px 4px' }}
              >
                <Icon name="x" />
              </button>
            </div>
          )}

          {/* Textarea */}
          <div style={{ position: 'relative' }}>
            <textarea
              ref={textareaRef}
              id="entry"
              rows={focusMode ? 1 : 2}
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
                // Detecta URL colada sozinha no campo
                const trimmed = val.trim()
                if (/^https?:\/\/\S{10,}$/.test(trimmed)) setPendingUrl(trimmed)
                else setPendingUrl(null)
                // Sync do rascunho entre dispositivos (debounce 600ms)
                if (activeKey) {
                  if (draftSyncTimerRef.current) clearTimeout(draftSyncTimerRef.current)
                  draftSyncTimerRef.current = setTimeout(() => {
                    rememberSent(val)
                    api('/api/draft', { key: activeKey, text: val })
                  }, 600)
                }
              }}
              onKeyDown={e => {
                // Navegação no dropdown de slash commands
                if (slashOpen) {
                  const query = text.slice(1).toLowerCase()
                  const filtered = filterCards(visibleCards(quickPrompts, { isMobile: isMobile, path: activeTab?.path }), query).slice(0, 8)
                  if (e.key === 'ArrowDown') {
                    e.preventDefault()
                    setSlashIndex(i => Math.min(i + 1, filtered.length - 1))
                    return
                  }
                  if (e.key === 'ArrowUp') {
                    e.preventDefault()
                    setSlashIndex(i => Math.max(i - 1, 0))
                    return
                  }
                  if (e.key === 'Enter' && slashIndex >= 0 && filtered[slashIndex]) {
                    e.preventDefault()
                    setText(filtered[slashIndex].text || '')
                    setSlashOpen(false)
                    setSlashIndex(-1)
                    setTimeout(() => autoResize(), 0)
                    return
                  }
                  if (e.key === 'Escape') {
                    setSlashOpen(false)
                    setSlashIndex(-1)
                    return
                  }
                }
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
                color: 'var(--z200)',
                fontFamily: 'inherit',
                padding: '2px 0 4px',
                maxHeight: 160,
                overflowY: 'auto',
              }}
              placeholder={
                isPipelineKickoff ? 'Descreva o que você quer implementar...'
                  : voiceActive ? 'gravando...'
                  : voiceTranscribing ? 'transcrevendo...'
                  : busy ? 'escreva para enfileirar...'
                  : 'Pergunte alguma coisa'
              }
            />
          </div>

          {/* Chip de contextos ativos */}
          {activeContexts.length > 0 && (
            <div className="ctx-inputbar-chip-row">
              <span className="ctx-inputbar-chip" title={activeContexts.map(c => `[${c._scope}] ${c.name || 'sem nome'}`).join('\n')}>
                <Icon name="pin" /> {activeContexts.length} contexto{activeContexts.length > 1 ? 's' : ''} ativo{activeContexts.length > 1 ? 's' : ''}
              </span>
              {text.startsWith('//') && (
                <span className="ctx-inputbar-bypass"><Icon name="skip" /> bypass ativo</span>
              )}
            </div>
          )}
          {/* Dica de bypass quando começa com // mas sem contextos ativos */}
          {!activeContexts.length && text.startsWith('//') && (
            <div className="ctx-inputbar-chip-row">
              <span className="ctx-inputbar-bypass"><Icon name="skip" /> nenhum contexto ativo para ignorar</span>
            </div>
          )}

          {/* Linha de ações */}
          <div className="flex items-center gap-2 pt-1">
            {/* Anexar arquivo */}
            <button
              title="Anexar arquivo (ou Ctrl+V para colar imagem)"
              onClick={() => fileInputRef.current && fileInputRef.current.click()}
              style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--z500)', padding: '3px', display: 'flex', alignItems: 'center' }}
              className="hover:text-zinc-300 transition-colors focus:outline-none"
            >
              {stagedFiles.some(f => f.loading) ? <span style={{ fontSize: 15 }}><Icon name="working" /></span> : <Paperclip size={16} />}
            </button>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".pdf,.png,.jpg,.jpeg,.gif,.webp,.bmp,.md,.txt,.csv,.json,.py,.js,.ts,.jsx,.tsx,.html,.css,.zip,.docx,.doc,.xlsx,.xls,.pptx,.xml,.yaml,.yml,.toml,.sh,.bash,.rb,.go,.java,.rs,.php,.swift,.kt,.sql"
              style={{ display: 'none' }}
              onChange={uploadFile}
            />

            {/* Abrir terminal */}
            <button
              onClick={() => openTerminal(activeKey)}
              title="Abrir terminal do projeto"
              disabled={!activeKey}
              className="hover:text-zinc-300 transition-colors focus:outline-none"
              style={{ background: 'transparent', border: 'none', cursor: activeKey ? 'pointer' : 'default', color: 'var(--z500)', padding: '3px', display: 'flex', alignItems: 'center', opacity: activeKey ? 1 : 0.4 }}
            >
              <TerminalIcon size={16} />
            </button>

            {/* Enfileirar prompt */}
            {canEnqueue && (
              <button
                onClick={enqueue}
                title="Enfileirar (enviar depois)"
                className="hover:text-zinc-300 transition-colors focus:outline-none"
                style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--z500)', padding: '3px', display: 'flex', alignItems: 'center' }}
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
                  color: voiceActive ? 'rgb(52 211 153)' : 'var(--z500)',
                }}
              >
                {voiceTranscribing ? <Icon name="working" /> : voiceActive ? <Icon name="stop-sq" /> : <Icon name="mic" />}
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
                style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--z500)', padding: '3px', fontSize: 14 }}
              >
                {improving ? <Icon name="working" /> : <Sparkles size={16} />}
              </button>
            )}

            {/* Estimativa de tokens */}
            {estTokens > 0 && (
              <span style={{ fontSize: 11, color: 'var(--z600)', marginLeft: 4 }}>
                ~{estTokens.toLocaleString()} tok
              </span>
            )}

            <div style={{ flex: 1 }} />

            {/* Botão sem distrações */}
            <button
              onClick={() => dispatch({ type: 'TOGGLE_FOCUS_MODE' })}
              title={focusMode ? 'Sair do modo sem distrações' : 'Sem distrações'}
              type="button"
              className="hover:text-zinc-300 transition-colors focus:outline-none"
              style={{ background: 'transparent', border: 'none', cursor: 'pointer', padding: '3px', display: 'flex', alignItems: 'center', color: focusMode ? 'rgb(251 146 60)' : 'var(--z500)' }}
            >
              {focusMode ? <Minimize2 size={15} /> : <Maximize2 size={15} />}
            </button>

            {/* Botão enviar */}
            <button
              onClick={() => { if (voiceActive) stopVoice(); sendMsg() }}
              disabled={!canSend && !busy}
              title={!activeTab?.path
                ? 'Aguardando aba carregar...'
                : activeContexts.length > 0 && !text.startsWith('//')
                  ? `${withShortcut('Enviar', 'send')}\n\nSerá injetado antes da mensagem:\n${activeContexts.map(c => `• [${c._scope}] ${c.name || 'sem nome'}`).join('\n')}`
                  : withShortcut('Enviar', 'send')
              }
              className="flex items-center justify-center rounded-lg transition-colors focus:outline-none focus-visible:ring-1 focus-visible:ring-zinc-400"
              style={{
                width: 30, height: 30, flexShrink: 0, border: 'none', cursor: text.trim() ? 'pointer' : 'default',
                background: text.trim() ? 'rgb(234 88 12)' : 'var(--z800)',
                color: text.trim() ? 'white' : 'var(--z500)',
              }}
            >
              {busy ? <span style={{ fontSize: 14 }}>…</span> : !activeTab?.path ? <span style={{ fontSize: 12 }}><Icon name="working" /></span> : <ArrowUp size={15} />}
            </button>
          </div>
        </div>
      </div>

      {inputError && (
        <div
          className="voice-error"
          onClick={() => setInputError(null)}
          title="Clique para fechar"
        >
          {inputError}
          <span className="voice-error-close"><Icon name="x" /></span>
        </div>
      )}
    </div>
  )
}
