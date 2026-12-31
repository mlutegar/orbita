// P10.1.13 — ditado no composer do Brain: gravar -> transcrever -> rascunho editável. NUNCA envia sozinho.
// Permissão do microfone só no clique; tracks/timers/requisições liberados em toda saída (parar, cancelar, erro, troca de conversa, saída da página).
import React, { useCallback, useEffect, useRef, useState } from 'react'
import Icon from '../Icon'
import { useApp } from '../../context/AppContext'
import { T, api } from '../../api'
import { oPost } from './obrainApi'
import './voice.css'
import { MAX_RECORD_S, AUDIO_EXT, pickMime, voiceSupport, fmtDur, blobToWav16k, insertAtCaret, swapSegment, voiceErrorText, voiceErrorCode, httpsTarget } from '../../utils/voiceUtil'

const MAX_UPLOAD_BYTES = 16 * 1024 * 1024
const MAX_FILE_BYTES = 60 * 1024 * 1024
const ADJ_KEY = 'obrain_voice_adjust'
const readAdjust = () => { try { return localStorage.getItem(ADJ_KEY) !== '0' } catch { return true } }
const newUid = () => (globalThis.crypto?.randomUUID?.() || `v${Date.now()}${Math.random().toString(16).slice(2)}`)

// scope 'brain' (convId = conversa do Brain) | 'tab' (convId = chave da aba normal). Mesmo serviço/limites no servidor.
export function useVoiceInput({ convId, textRef, setText, taRef, scope = 'brain', onInserted }) {
  const [phase, setPhase] = useState('idle')          // idle | recording | transcribing | error | unsupported
  const [elapsed, setElapsed] = useState(0)
  const [error, setError] = useState('')
  const [errCode, setErrCode] = useState('')           // insecure | denied | capture | ''
  const [httpsInfo, setHttpsInfo] = useState(null)    // GET /api/https-access (só quando o contexto é inseguro)
  const [notice, setNotice] = useState(null)          // { adjusted, original, engine, external } após inserir
  const [adjust, setAdjustState] = useState(readAdjust)
  const [info, setInfo] = useState(null)              // motor efetivo (status do servidor) durante a transcrição
  const [settingsOpen, setSettingsOpen] = useState(false)
  const fileRef = useRef(null)
  const base = scope === 'tab' ? '/api/voice' : '/api/obrain/voice'
  const R = useRef({ rec: null, stream: null, chunks: [], timer: 0, t0: 0, ac: null, uid: '', blob: null, caret: null, textAt: '', mime: '', gen: 0, stopping: false, discard: false })
  const phaseRef = useRef('idle')
  const go = (p) => { phaseRef.current = p; setPhase(p) }
  const adjustRef = useRef(adjust)
  adjustRef.current = adjust
  const convRef = useRef(convId)
  convRef.current = convId

  const release = useCallback(() => {
    const r = R.current
    clearInterval(r.timer); r.timer = 0
    try { r.stream?.getTracks().forEach(t => { t.onended = null; t.stop() }) } catch { /* já parado */ }
    r.stream = null
    if (r.rec) { r.rec.ondataavailable = null; r.rec.onstop = null; r.rec.onerror = null; try { if (r.rec.state !== 'inactive') r.rec.stop() } catch { /* já parado */ } }
    r.rec = null
  }, [])

  // cancela tudo (gravação, requisição, áudio retido). Chamado também em troca de conversa, ocultar página e desmontagem.
  const reset = useCallback((tell = true) => {
    const r = R.current
    r.gen++; r.discard = true
    release()
    if (r.ac) { try { r.ac.abort() } catch { /* ok */ } r.ac = null }
    if (tell && r.uid && convRef.current && phaseRef.current === 'transcribing') {
      if (scope === 'tab') api('/api/voice/cancel', { tab: convRef.current, uid: r.uid }, { noRetry: true }).catch(() => {})
      else oPost('voice/cancel', { conv_id: convRef.current, uid: r.uid }).catch(() => {})
    }
    r.chunks = []; r.blob = null; r.uid = ''
    setElapsed(0); setError('')
  }, [release])

  useEffect(() => { reset(); go('idle'); setNotice(null) }, [convId]) // eslint-disable-line react-hooks/exhaustive-deps
  const stopRef = useRef(() => {})
  useEffect(() => {
    const hide = () => { if (document.visibilityState === 'hidden' && phaseRef.current === 'recording') stopRef.current() }   // sem gravar em segundo plano
    const gone = () => { reset(); go('idle') }
    document.addEventListener('visibilitychange', hide); window.addEventListener('pagehide', gone)
    return () => { document.removeEventListener('visibilitychange', hide); window.removeEventListener('pagehide', gone); reset() }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const loadStatus = useCallback(async () => {
    try { const r = await fetch(`${base}/status?t=${encodeURIComponent(T)}`); const j = await r.json(); return j.ok ? j : null } catch { return null }
  }, [base])

  const setAdjust = (v) => { setAdjustState(v); try { localStorage.setItem(ADJ_KEY, v ? '1' : '0') } catch { /* sem storage */ } }

  const insert = useCallback((res) => {
    const r = R.current
    const caret = textRef.current === r.textAt ? r.caret : null           // texto mudou durante a transcrição -> anexa ao fim
    const out = insertAtCaret(textRef.current, res.text, caret)
    setText(out.text)
    setNotice({ adjusted: res.text, original: res.original, engine: res.engine, external: res.external, label: res.label, params: res.params, input: res.input, duration: res.duration, elapsed: res.elapsed, source: R.current.src })
    requestAnimationFrame(() => { onInserted?.(); const ta = taRef.current; if (ta) { try { ta.focus(); ta.setSelectionRange(out.end, out.end) } catch { /* ok */ } } })
  }, [setText, textRef, taRef, onInserted])

  const transcribe = useCallback(async (blob, keepInfo) => {
    const r = R.current
    const gen = ++r.gen
    r.discard = false
    r.blob = blob; r.uid = r.uid || newUid()
    setError(''); go('transcribing')
    const ac = new AbortController(); r.ac = ac
    const tid = setTimeout(() => ac.abort(), 130000)
    clearInterval(r.timer); r.t0 = Date.now(); setElapsed(0); if (!keepInfo) setInfo(null)
    const tmr = setInterval(() => setElapsed((Date.now() - r.t0) / 1000), 500); r.timer = tmr   // tempo decorrido real
    loadStatus().then(j => { if (gen === r.gen) setInfo(j?.effective || null) })             // motor que o servidor vai usar
    const fail = (msg) => { if (gen === r.gen) { setError(msg); go('error') } }
    try {
      let body = blob
      if (!/wav/i.test(blob.type || '')) {
        try { body = await blobToWav16k(blob) } catch { body = blob }       // sem decodificador: tenta o original (o servidor só aceita se tiver ffmpeg)
      }
      if (gen !== r.gen) return
      if (body.size > MAX_UPLOAD_BYTES) return fail('Áudio longo demais (máximo de 5 minutos).')
      const conv = convRef.current
      const url = scope === 'tab' ? `/api/voice/transcribe?tab=${encodeURIComponent(conv)}` : `/api/obrain/voice/transcribe?conv=${encodeURIComponent(conv)}`
      const res = await fetch(`${url}&uid=${encodeURIComponent(r.uid)}&normalize=${adjustRef.current ? 1 : 0}&t=${encodeURIComponent(T)}`,
        { method: 'POST', body, signal: ac.signal, headers: { 'Content-Type': 'application/octet-stream' } })
      const j = await res.json().catch(() => ({}))
      if (gen !== r.gen) return
      if (j.code === 'consent_required' && !r.askedConsent) {            // 1ª vez com a Groq: pede o ok e repete a chamada
        r.askedConsent = true
        if (!window.confirm('O áudio será enviado à Groq (api.groq.com) para ser transcrito. Só o áudio desta gravação; nada é enviado sem você gravar. Permitir?')) return fail('Transcrição cancelada: sem permissão para enviar o áudio à Groq.')
        const cfg = scope === 'tab' ? '/api/voice/config' : '/api/obrain/voice/config'
        const cr = await fetch(`${cfg}?t=${encodeURIComponent(T)}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ groq_consent: true }) })
        if (!cr.ok) return fail('Não consegui salvar a permissão. Tente de novo.')
        r.askedConsent = false
        return transcribe(blob, true)
      }
      if (!res.ok || !j.ok) return fail(j.error || `Falha na transcrição (HTTP ${res.status}).`)
      r.blob = null; r.uid = ''; r.ac = null
      insert(j); go('idle')
    } catch (e) {
      if (gen !== r.gen) return
      fail(e?.name === 'AbortError' ? 'A transcrição demorou demais.' : 'Sem conexão com o Órbita. Tente de novo.')
    } finally { clearTimeout(tid); clearInterval(tmr) }
  }, [insert, scope, loadStatus]) // eslint-disable-line react-hooks/exhaustive-deps

  const finishRecording = useCallback(() => {
    const r = R.current
    const parts = r.chunks; const type = r.mime || parts[0]?.type || 'audio/webm'
    release()
    if (r.discard) { r.chunks = []; return }
    const blob = new Blob(parts, { type }); r.chunks = []
    if (blob.size < 200) { setError('Não captei áudio. Verifique o microfone e tente de novo.'); go('error'); return }
    r.uid = ''; transcribe(blob)
  }, [release, transcribe])

  const stop = useCallback(() => {
    const r = R.current
    if (phaseRef.current !== 'recording' || !r.rec) return
    r.stopping = true
    try { r.rec.state !== 'inactive' ? r.rec.stop() : finishRecording() } catch { finishRecording() }
  }, [finishRecording])

  stopRef.current = stop

  const start = useCallback(async () => {
    if (!convRef.current || phaseRef.current === 'recording' || phaseRef.current === 'transcribing' || R.current.starting) return   // duplo clique
    setNotice(null)
    const sup = voiceSupport()
    if (!sup.ok) {
      setError(sup.reason); setErrCode(sup.code); go('unsupported')
      if (sup.code === 'insecure') {
        fetch('/api/https-access', { credentials: 'same-origin' }).then(r => r.ok ? r.json() : null).then(j => setHttpsInfo(j)).catch(() => setHttpsInfo(null))
      }
      return
    }
    const r = R.current
    r.starting = true
    r.gen++; r.discard = false; r.chunks = []; r.blob = null; r.uid = ''; r.src = null
    const ta = taRef.current
    r.caret = ta ? ta.selectionStart : null; r.textAt = textRef.current
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })   // permissão: só aqui, no clique
      if (r.discard || convRef.current === null) { stream.getTracks().forEach(t => t.stop()); return }
      r.stream = stream
      const mime = pickMime()
      const rec = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream)
      r.mime = rec.mimeType || mime; r.rec = rec; r.stopping = false
      rec.ondataavailable = (e) => { if (e.data && e.data.size) r.chunks.push(e.data) }
      rec.onstop = finishRecording
      rec.onerror = () => { reset(false); setError('Erro durante a gravação.'); setErrCode('capture'); go('error') }
      stream.getTracks().forEach(t => { t.onended = () => { if (phaseRef.current === 'recording') stop() } })   // microfone desconectado
      rec.start(1000)
      r.t0 = Date.now(); setElapsed(0); setError('')
      r.timer = setInterval(() => { const s = (Date.now() - r.t0) / 1000; setElapsed(s); if (s >= MAX_RECORD_S) stop() }, 250)
      go('recording')
    } catch (e) {
      release(); setError(voiceErrorText(e)); setErrCode(voiceErrorCode(e)); go('error')
    } finally { r.starting = false }
  }, [finishRecording, release, reset, stop, taRef, textRef])

  const cancel = useCallback(() => { reset(true); go('idle') }, [reset])
  const retry = useCallback(() => { const b = R.current.blob; if (b) transcribe(b); else start() }, [start, transcribe])
  const dismiss = useCallback(() => { reset(false); go('idle') }, [reset])

  const pickFile = useCallback((file) => {
    if (!file || !convRef.current || phaseRef.current === 'transcribing' || phaseRef.current === 'recording') return
    setNotice(null)
    if (!(file.type?.startsWith('audio/') || AUDIO_EXT.test(file.name || ''))) { setError('Esse arquivo não parece ser de áudio.'); go('error'); return }
    if (file.size > MAX_FILE_BYTES) { setError('Arquivo de áudio grande demais (máximo de 60 MB).'); go('error'); return }
    const r = R.current
    r.caret = taRef.current ? taRef.current.selectionStart : null; r.textAt = textRef.current; r.uid = ''
    r.src = { format: (/\.([a-z0-9]+)$/i.exec(file.name || '')?.[1] || file.type || 'áudio').toLowerCase(), bytes: file.size }   // arquivo original (o navegador converte para WAV antes de enviar)
    transcribe(file)
  }, [taRef, textRef, transcribe])

  const useOriginal = useCallback(() => {
    if (!notice) return
    const next = swapSegment(textRef.current, notice.adjusted, notice.original)
    if (next !== null) setText(next)
    setNotice(null)
  }, [notice, setText, textRef])

  const openFile = useCallback(() => { if (convRef.current) fileRef.current?.click() }, [])
  const toggleSettings = useCallback(() => setSettingsOpen(o => !o), [])

  return { fileRef, openFile, info, settingsOpen, toggleSettings, loadStatus, base, phase, elapsed, error, errCode, httpsInfo, notice, adjust, setAdjust, start, stop, cancel, retry, dismiss, pickFile, useOriginal, clearNotice: () => setNotice(null) }
}

export function VoiceButton({ v, disabled, className = 'ob-plus ob-mic', style, size = 18 }) {
  const rec = v.phase === 'recording', busy = v.phase === 'transcribing'
  return (
    <button type="button" className={`${className}${rec ? ' ob-rec' : ''}`} style={style} disabled={disabled || busy} data-testid="ob-mic"
      aria-pressed={rec} aria-label={rec ? 'Parar gravação' : 'Ditar mensagem'} title={rec ? 'Parar e transcrever' : 'Ditar por voz (o texto vai para o rascunho; nada é enviado)'}
      onClick={() => (rec ? v.stop() : v.start())}>
      <Icon name={rec ? 'stop-sq' : busy ? 'working' : 'mic'} size={size} />
    </button>
  )
}

const fmtBytes = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`)
const ENGINE_NOTE = (e) => (e ? `${e.label}${e.external ? ` — o áudio é enviado a ${e.destination}` : ' — processado neste PC'}` : 'verificando o motor…')

/** Parâmetros da requisição (sem chave nem cabeçalhos). `p` = params do servidor; `extra` = arquivo/duração/tempo quando já conhecidos. */
export function VoiceParams({ p, extra = {}, predicted }) {
  if (!p) return null
  const rows = [['Modelo', p.model], ['Idioma', p.language || 'automático'], ['Temperatura', p.temperature], ['Formato da resposta', p.response_format || 'texto'],
    ['Contexto (prompt)', p.prompt ?? p.initial_prompt ?? '(nenhum)'],
    ...(extra.input ? [['Arquivo', extra.source ? `${extra.source.format} · ${fmtBytes(extra.source.bytes)} (enviado como ${extra.input.format} ${fmtBytes(extra.input.bytes)}; processado como WAV ${fmtBytes(extra.input.wav_bytes)})` : `gravação · ${extra.input.format} ${fmtBytes(extra.input.bytes)}`]] : []),
    ...(extra.duration != null ? [['Duração do áudio', `${extra.duration}s`]] : []), ...(extra.elapsed != null ? [['Tempo de processamento', `${extra.elapsed}s`]] : [])]
  return (
    <details className="ob-voice-det" data-testid="ob-voice-params">
      <summary>Parâmetros{predicted ? ' previstos' : ' usados'}</summary>
      <dl>{rows.filter(([, v]) => v != null).map(([k, v]) => <React.Fragment key={k}><dt>{k}</dt><dd data-testid={`ob-vp-${k}`}>{String(v)}</dd></React.Fragment>)}</dl>
    </details>
  )
}

/** Ajustes de transcrição: só o que o motor atual suporta (Groq: modelo/idioma/temperatura/contexto; local: idioma/temperatura/contexto). */
function VoiceSettings({ v }) {
  const [st, setSt] = useState(null)
  const [f, setF] = useState(null)
  const [msg, setMsg] = useState('')
  useEffect(() => { let on = true; v.loadStatus().then(j => { if (!on || !j) return; setSt(j); const c = j.config; setF({ model: c.groq_model, language: c.language, temperature: c.temperature ?? '', context: c.context ?? (j.effective?.engine === 'groq' ? j.options.groq_context : j.options.local_context) }) }); return () => { on = false } }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  if (!f) return <div className="ob-voice" data-testid="ob-voice-settings">Carregando ajustes…</div>
  const groq = st.effective?.engine === 'groq'
  const save = async (reset) => {
    const body = { language: f.language, temperature: f.temperature === '' ? null : Number(f.temperature), context: reset ? null : f.context, ...(groq ? { groq_model: f.model } : {}) }
    try {
      const r = await fetch(`${v.base}/config?t=${encodeURIComponent(T)}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      const j = await r.json().catch(() => ({}))
      setMsg(r.ok && j.ok ? 'Ajustes salvos.' : (j.error || 'Não consegui salvar.'))
      if (reset && r.ok) v.loadStatus().then(x => x && setF(o => ({ ...o, context: groq ? x.options.groq_context : x.options.local_context })))
    } catch { setMsg('Sem conexão com o Órbita.') }
  }
  return (
    <div className="ob-voice ob-voice-set" data-testid="ob-voice-settings">
      <b>Ajustes da transcrição</b><span className="st-row-desc">{ENGINE_NOTE(st.effective)}</span>
      <label>Modelo {groq ? <select className="txt" value={f.model} onChange={e => setF({ ...f, model: e.target.value })} data-testid="ob-vs-model">{st.options.groq_models.map(m => <option key={m}>{m}</option>)}</select>
        : <span>{st.options.local_model} (definido pela instalação do Whisper)</span>}</label>
      <label>Idioma <select className="txt" value={f.language} onChange={e => setF({ ...f, language: e.target.value })} data-testid="ob-vs-lang">
        {['pt', 'en', 'es', 'fr', 'de', 'it', 'auto'].map(l => <option key={l} value={l}>{l === 'auto' ? 'detectar' : l}</option>)}</select></label>
      <label>Temperatura (0–1) <input className="txt" type="number" min="0" max="1" step="0.1" value={f.temperature} placeholder="padrão" onChange={e => setF({ ...f, temperature: e.target.value })} data-testid="ob-vs-temp" /></label>
      <label>Contexto (orienta a grafia; não é instrução) <textarea className="txt" rows={2} maxLength={st.options.context_max} value={f.context} onChange={e => setF({ ...f, context: e.target.value })} data-testid="ob-vs-ctx" /></label>
      <span className="ob-voice-btns"><button type="button" className="ob-link" onClick={() => save(false)} data-testid="ob-vs-save">Salvar</button>
        <button type="button" className="ob-link" onClick={() => save(true)}>Restaurar contexto padrão</button>
        <button type="button" className="ob-link" onClick={v.toggleSettings}>Fechar</button></span>
      {msg && <span role="status">{msg}</span>}
    </div>
  )
}

/** Botão (link) para abrir o MESMO Órbita pelo HTTPS privado validado. Nova aba: esta página e o rascunho ficam intactos. */
function HttpsOpen({ info }) {
  const { dispatch } = useApp()
  const href = httpsTarget(info)
  const steps = () => {
    dispatch({ type: 'SET_SCREEN', screen: 'settings' })
    window.dispatchEvent(new CustomEvent('orbita-settings-section', { detail: 'tailscale' }))
  }
  const link = <button type="button" className="ob-link" onClick={steps} data-testid="ob-voice-https-steps">Ver HTTPS em Configurações › Tailscale</button>
  if (href) return <><a className="ob-link" href={href} target="_blank" rel="noopener noreferrer" data-testid="ob-voice-https">Abrir em HTTPS (microfone)</a>{link}</>
  if (!info) return link
  const msg = info.state === 'funnel_blocked' ? 'A rota HTTPS existente está pública; por segurança ela não é usada.'
    : 'O HTTPS privado ainda não está configurado neste computador. O administrador encontra os passos em Configurações › Tailscale.'
  return <><span className="ob-voice-hint" data-testid="ob-voice-https-help" data-state={info.state}>{msg}</span>{link}</>
}

export function VoiceStrip({ v }) {
  const { phase, notice } = v
  const fileInput = <input ref={v.fileRef} type="file" accept="audio/*,.m4a,.mp3,.wav,.ogg,.opus,.webm,.aac,.flac" hidden data-testid="ob-voice-file" onChange={e => { v.pickFile(e.target.files?.[0]); e.target.value = '' }} />
  const settings = v.settingsOpen ? <VoiceSettings v={v} /> : null
  if (phase === 'idle' && !notice) return <>{fileInput}{settings}</>
  const pickBtn = <button type="button" className="ob-link" onClick={v.openFile} data-testid="ob-voice-upload">Transcrever um arquivo de áudio</button>
  return (
    <>{fileInput}{settings}<div className={`ob-voice${phase === 'error' || phase === 'unsupported' ? ' err' : ''}`} role="status" aria-live="polite" data-testid="ob-voice" data-phase={phase}>
      {phase === 'recording' && <>
        <span className="ob-rec-dot" aria-hidden="true" /><span data-testid="ob-voice-time">Gravando {fmtDur(v.elapsed)}</span>
        <label className="ob-voice-adj"><input type="checkbox" checked={v.adjust} onChange={e => v.setAdjust(e.target.checked)} data-testid="ob-voice-adjust" /> Ajustar fala</label>
        <button type="button" className="ob-link" onClick={v.stop} data-testid="ob-voice-stop">Parar</button>
        <button type="button" className="ob-link" onClick={v.cancel} data-testid="ob-voice-cancel">Cancelar</button>
      </>}
      {phase === 'transcribing' && <>
        <span className="ob-spin" aria-hidden="true" /><span data-testid="ob-voice-engine">Transcrevendo — {ENGINE_NOTE(v.info)} · <span data-testid="ob-voice-time">{fmtDur(v.elapsed)}</span></span>
        <VoiceParams p={v.info?.params} predicted />
        <button type="button" className="ob-link" onClick={v.cancel} data-testid="ob-voice-cancel">Cancelar</button>
      </>}
      {phase === 'error' && <>
        <span data-testid="ob-voice-err" data-code={v.errCode}>{v.error}</span>
        <button type="button" className="ob-link" onClick={v.retry} data-testid="ob-voice-retry">Tentar novamente</button>
        <button type="button" className="ob-link" onClick={v.dismiss} data-testid="ob-voice-dismiss">Descartar</button>
      </>}
      {phase === 'unsupported' && <>
        <span data-testid="ob-voice-err" data-code={v.errCode}>{v.error}</span>
        {v.errCode === 'insecure' && <HttpsOpen info={v.httpsInfo} />}
        {pickBtn}
        <button type="button" className="ob-link" onClick={v.dismiss} data-testid="ob-voice-dismiss">Fechar</button>
      </>}
      {phase === 'idle' && notice && <>
        <span>Ditado inserido no rascunho{notice.external ? ' (via serviço externo)' : ''}. Revise antes de enviar.</span>
        <VoiceParams p={notice.params} extra={notice} />
        {notice.adjusted !== notice.original && <button type="button" className="ob-link" onClick={v.useOriginal} data-testid="ob-voice-original">Usar texto original</button>}
        <label className="ob-voice-adj"><input type="checkbox" checked={v.adjust} onChange={e => v.setAdjust(e.target.checked)} data-testid="ob-voice-adjust" /> Ajustar fala</label>
        <button type="button" className="ob-link" onClick={v.clearNotice} aria-label="Fechar aviso" data-testid="ob-voice-close"><Icon name="x" size={14} /></button>
      </>}
    </div></>
  )
}
