// P10.1.13 — ditado no composer do Brain: gravar -> transcrever -> rascunho editável. NUNCA envia sozinho.
// Permissão do microfone só no clique; tracks/timers/requisições liberados em toda saída (parar, cancelar, erro, troca de conversa, saída da página).
import React, { useCallback, useEffect, useRef, useState } from 'react'
import Icon from '../Icon'
import { T, api } from '../../api'
import { oGet, oPost } from './obrainApi'
import { Card } from '../settings/ui'
import './voice.css'
import { MAX_RECORD_S, AUDIO_EXT, pickMime, voiceSupport, fmtDur, blobToWav16k, insertAtCaret, swapSegment, voiceErrorText } from '../../utils/voiceUtil'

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
  const [notice, setNotice] = useState(null)          // { adjusted, original, engine, external, details } após inserir
  const [stage, setStage] = useState('')              // etapa real: converting | uploading | engine
  const [engineInfo, setEngineInfo] = useState(null)  // motor que será/está usado (do servidor), exibido durante a transcrição
  const fileRef = useRef(null)
  const [adjust, setAdjustState] = useState(readAdjust)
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

  const setAdjust = (v) => { setAdjustState(v); try { localStorage.setItem(ADJ_KEY, v ? '1' : '0') } catch { /* sem storage */ } }

  const insert = useCallback((res) => {
    const r = R.current
    const caret = textRef.current === r.textAt ? r.caret : null           // texto mudou durante a transcrição -> anexa ao fim
    const out = insertAtCaret(textRef.current, res.text, caret)
    setText(out.text)
    setNotice({ adjusted: res.text, original: res.original, engine: res.engine, external: res.external, details: res.details || null })
    requestAnimationFrame(() => { onInserted?.(); const ta = taRef.current; if (ta) { try { ta.focus(); ta.setSelectionRange(out.end, out.end) } catch { /* ok */ } } })
  }, [setText, textRef, taRef, onInserted])

  const transcribe = useCallback(async (blob) => {
    const r = R.current
    const gen = ++r.gen
    r.discard = false
    r.blob = blob; r.uid = r.uid || newUid()
    setError(''); go('transcribing'); setStage('converting')
    const ac = new AbortController(); r.ac = ac
    const tid = setTimeout(() => ac.abort(), 130000)
    const fail = (msg) => { if (gen === r.gen) { setError(msg); go('error') } }
    try {
      let body = blob
      setEngineInfo(null); setStage('converting')
      const stUrl = scope === 'tab' ? '/api/voice/status' : '/api/obrain/voice/status'
      fetch(`${stUrl}?t=${encodeURIComponent(T)}`, { signal: ac.signal }).then(x => x.json()).then(st => {   // motor real escolhido (sem trocar em silêncio)
        if (gen !== r.gen) return
        const e = (st.engines || []).find(x => x.id === st.current)
        if (e) setEngineInfo({ id: e.id, label: e.label, model: e.model, external: e.external, destination: e.destination })
      }).catch(() => {})
      if (!/wav/i.test(blob.type || '')) {
        try { body = await blobToWav16k(blob) } catch { body = blob }       // sem decodificador: tenta o original (o servidor só aceita se tiver ffmpeg)
      }
      if (gen !== r.gen) return
      if (body.size > MAX_UPLOAD_BYTES) return fail('Áudio longo demais (máximo de 5 minutos).')
      const conv = convRef.current
      setStage('uploading')
      const base = scope === 'tab' ? `/api/voice/transcribe?tab=${encodeURIComponent(conv)}` : `/api/obrain/voice/transcribe?conv=${encodeURIComponent(conv)}`
      const res = await fetch(`${base}&uid=${encodeURIComponent(r.uid)}&lang=pt&normalize=${adjustRef.current ? 1 : 0}&t=${encodeURIComponent(T)}`,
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
        return transcribe(blob)
      }
      if (j.engine) setEngineInfo(i => ({ ...(i || {}), id: j.engine, label: j.details?.provider || i?.label, model: j.details?.model, external: j.external }))
      if (!res.ok || !j.ok) return fail(j.error || `Falha na transcrição (HTTP ${res.status}).`)
      r.blob = null; r.uid = ''; r.ac = null
      insert(j); go('idle')
    } catch (e) {
      if (gen !== r.gen) return
      fail(e?.name === 'AbortError' ? 'A transcrição demorou demais.' : 'Sem conexão com o Órbita. Tente de novo.')
    } finally { clearTimeout(tid) }
  }, [insert, scope]) // eslint-disable-line react-hooks/exhaustive-deps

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
    if (!sup.ok) { setError(sup.reason); go('unsupported'); return }
    const r = R.current
    r.starting = true
    r.gen++; r.discard = false; r.chunks = []; r.blob = null; r.uid = ''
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
      rec.onerror = () => { reset(false); setError('Erro durante a gravação.'); go('error') }
      stream.getTracks().forEach(t => { t.onended = () => { if (phaseRef.current === 'recording') stop() } })   // microfone desconectado
      rec.start(1000)
      r.t0 = Date.now(); setElapsed(0); setError('')
      r.timer = setInterval(() => { const s = (Date.now() - r.t0) / 1000; setElapsed(s); if (s >= MAX_RECORD_S) stop() }, 250)
      go('recording')
    } catch (e) {
      release(); setError(voiceErrorText(e)); go('error')
    } finally { r.starting = false }
  }, [finishRecording, release, reset, stop, taRef, textRef])

  const cancel = useCallback(() => { reset(true); go('idle') }, [reset])
  const retry = useCallback(() => { const b = R.current.blob; if (b) transcribe(b); else start() }, [start, transcribe])
  const dismiss = useCallback(() => { reset(false); go('idle') }, [reset])

  const pickAudio = useCallback(() => fileRef.current?.click(), [])
  const pickFile = useCallback((file) => {
    if (!file || !convRef.current || phaseRef.current === 'transcribing' || phaseRef.current === 'recording') return
    setNotice(null)
    if (!(file.type?.startsWith('audio/') || AUDIO_EXT.test(file.name || ''))) { setError('Esse arquivo não parece ser de áudio. Formatos aceitos: MP3, OGG, WAV, M4A, WebM e FLAC.'); go('error'); return }
    if (file.size > MAX_FILE_BYTES) { setError('Arquivo de áudio grande demais (máximo de 60 MB).'); go('error'); return }
    const r = R.current
    r.caret = taRef.current ? taRef.current.selectionStart : null; r.textAt = textRef.current; r.uid = ''
    transcribe(file)
  }, [taRef, textRef, transcribe])

  const useOriginal = useCallback(() => {
    if (!notice) return
    const next = swapSegment(textRef.current, notice.adjusted, notice.original)
    if (next !== null) setText(next)
    setNotice(null)
  }, [notice, setText, textRef])

  return { fileRef, pickAudio, stage, engineInfo, phase, elapsed, error, notice, adjust, setAdjust, start, stop, cancel, retry, dismiss, pickFile, useOriginal, clearNotice: () => setNotice(null) }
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

/** Configurações: escolha do motor (nunca troca sozinho), disponibilidade, modelo e parâmetros suportados. */
export function VoiceEngineCard() {
  const [st, setSt] = useState(null)
  const [msg, setMsg] = useState('')
  const load = useCallback(() => oGet('voice/status').then(r => { if (r.ok) setSt(r) }), [])
  useEffect(() => { load() }, [load])
  if (!st) return null
  const save = async (body) => { const r = await oPost('voice/config', body); setMsg(r.ok ? 'Salvo.' : (r.error || 'Falhou.')); load() }
  const choices = [['auto', 'Automático (Groq se houver GROQ_API_KEY; senão Whisper local)'], ['groq', 'Groq'], ['local_whisper', 'Whisper local'], ['off', 'Desligado']]
  const shown = st.engines.filter(e => e.id === 'groq' || e.id === 'local_whisper')
  return (
    <Card icon="mic" title="Transcrição de áudio" desc="Motor usado no ditado e em “Transcrever áudio”. Se o motor escolhido falhar, o Órbita avisa; não troca de motor sozinho.">
      <div data-testid="ob-voice-engine-card">
        <select className="txt" value={st.config.engine} onChange={e => save({ engine: e.target.value })} aria-label="Motor de transcrição" data-testid="ob-voice-engine-select">
          {choices.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        {shown.map(e => (
          <div key={e.id} className="st-row-desc" style={{ marginTop: 8 }} data-testid={`ob-voice-eng-${e.id}`}>
            <b>{e.provider || e.label}</b> — {e.available ? 'disponível' : `indisponível: ${e.reason}`}{e.external ? ` · externo (${e.destination})` : ' · neste PC'}<br />
            Modelo: {e.model || '—'} · Parâmetros: {Object.entries(e.params || {}).filter(([, v]) => v !== null && v !== undefined).map(([k, v]) => `${k}=${String(v)}`).join(', ') || '—'}
          </div>
        ))}
        <div className="st-row-desc" style={{ marginTop: 6 }}>Em uso agora: {st.current ? (shown.find(e => e.id === st.current)?.provider || st.current) : 'nenhum'} · Formatos: MP3, OGG, WAV, M4A, WebM, FLAC (máx. 5 min){st.ffmpeg ? '' : '; a conversão é feita no navegador'}.</div>
        {msg && <div className="st-row-desc" role="status">{msg}</div>}
      </div>
    </Card>
  )
}

const fmtBytes = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round((n || 0) / 1024))} KB`)

/** Detalhes expansíveis: só o que o servidor de fato usou. Prompt já vem mascarado; chaves/cabeçalhos nunca chegam aqui. */
export function VoiceDetails({ d }) {
  const p = d.params || {}
  const rows = [['Provedor', d.provider], ['Modelo', d.model], ['Idioma', p.language], ['Temperatura', p.temperature ?? 'padrão do modelo'], ['Formato de resposta', p.response_format || 'texto'],
    ['Duração do áudio', `${d.duration}s`], ['Tamanho enviado', fmtBytes(d.size_bytes)], ['Tempo de processamento', `${d.elapsed}s`]]
  const extra = Object.entries(p).filter(([k, v]) => !['language', 'temperature', 'response_format'].includes(k) && v !== null && v !== undefined)
  return (
    <details className="ob-voice-det" data-testid="ob-voice-details" style={{ width: '100%' }}>
      <summary>Detalhes da transcrição</summary>
      <dl style={{ margin: '4px 0', display: 'grid', gridTemplateColumns: 'auto 1fr', gap: '2px 10px', fontSize: 12 }}>
        {rows.map(([k, v]) => <React.Fragment key={k}><dt>{k}</dt><dd style={{ margin: 0 }}>{String(v)}</dd></React.Fragment>)}
        {extra.map(([k, v]) => <React.Fragment key={k}><dt>{k}</dt><dd style={{ margin: 0, wordBreak: 'break-word' }}>{String(v)}</dd></React.Fragment>)}
      </dl>
    </details>
  )
}

export function VoiceStrip({ v }) {
  const fileRef = v.fileRef
  const { phase, notice } = v
  if (phase === 'idle' && !notice) return <input ref={fileRef} type="file" accept=".mp3,.ogg,.wav,.m4a,.webm,.flac,audio/mpeg,audio/ogg,audio/wav,audio/x-wav,audio/mp4,audio/x-m4a,audio/webm,audio/flac" hidden data-testid="ob-voice-file" onChange={e => { v.pickFile(e.target.files?.[0]); e.target.value = '' }} />
  const pickBtn = <button type="button" className="ob-link" onClick={v.pickAudio} data-testid="ob-voice-upload">Transcrever um arquivo de áudio</button>
  return (
    <div className={`ob-voice${phase === 'error' || phase === 'unsupported' ? ' err' : ''}`} role="status" aria-live="polite" data-testid="ob-voice" data-phase={phase}>
      <input ref={fileRef} type="file" accept=".mp3,.ogg,.wav,.m4a,.webm,.flac,audio/mpeg,audio/ogg,audio/wav,audio/x-wav,audio/mp4,audio/x-m4a,audio/webm,audio/flac" hidden data-testid="ob-voice-file" onChange={e => { v.pickFile(e.target.files?.[0]); e.target.value = '' }} />
      {phase === 'recording' && <>
        <span className="ob-rec-dot" aria-hidden="true" /><span data-testid="ob-voice-time">Gravando {fmtDur(v.elapsed)}</span>
        <label className="ob-voice-adj"><input type="checkbox" checked={v.adjust} onChange={e => v.setAdjust(e.target.checked)} data-testid="ob-voice-adjust" /> Ajustar fala</label>
        <button type="button" className="ob-link" onClick={v.stop} data-testid="ob-voice-stop">Parar</button>
        <button type="button" className="ob-link" onClick={v.cancel} data-testid="ob-voice-cancel">Cancelar</button>
      </>}
      {phase === 'transcribing' && <>
        <span className="ob-spin" aria-hidden="true" />
        <span data-testid="ob-voice-engine">{({ converting: 'Preparando o áudio…', uploading: 'Enviando e transcrevendo…', engine: 'Transcrevendo…' })[v.stage] || 'Transcrevendo…'}{v.engineInfo?.label ? ` Motor: ${v.engineInfo.label}${v.engineInfo.model ? ` (${v.engineInfo.model})` : ''}${v.engineInfo.external ? ' · serviço externo' : ' · neste PC'}` : ''}</span>
        <button type="button" className="ob-link" onClick={v.cancel} data-testid="ob-voice-cancel">Cancelar</button>
      </>}
      {phase === 'error' && <>
        <span data-testid="ob-voice-err">{v.error}</span>
        <button type="button" className="ob-link" onClick={v.retry} data-testid="ob-voice-retry">Tentar novamente</button>
        <button type="button" className="ob-link" onClick={v.dismiss} data-testid="ob-voice-dismiss">Descartar</button>
      </>}
      {phase === 'unsupported' && <>
        <span data-testid="ob-voice-err">{v.error}</span>{pickBtn}
        <button type="button" className="ob-link" onClick={v.dismiss} data-testid="ob-voice-dismiss">Fechar</button>
      </>}
      {phase === 'idle' && notice && <>
        <span>Texto inserido no rascunho{notice.details?.provider ? ` (${notice.details.provider}${notice.external ? ', serviço externo' : ', neste PC'})` : notice.external ? ' (via serviço externo)' : ''}. Revise antes de enviar.</span>
        {notice.details && <VoiceDetails d={notice.details} />}
        {notice.adjusted !== notice.original && <button type="button" className="ob-link" onClick={v.useOriginal} data-testid="ob-voice-original">Usar texto original</button>}
        <label className="ob-voice-adj"><input type="checkbox" checked={v.adjust} onChange={e => v.setAdjust(e.target.checked)} data-testid="ob-voice-adjust" /> Ajustar fala</label>
        <button type="button" className="ob-link" onClick={v.clearNotice} aria-label="Fechar aviso" data-testid="ob-voice-close"><Icon name="x" size={14} /></button>
      </>}
    </div>
  )
}
