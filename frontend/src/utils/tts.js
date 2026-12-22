// P10.1.23.3 — leitura em voz alta (edge-tts no servidor). Um único controlador para o app inteiro:
// só uma resposta fala por vez (abas e Brain não se sobrepõem) e cada id é lido no máximo uma vez no auto.
import { api } from '../api'

const LS = { consent: 'orbita_tts_consent', voice: 'orbita_tts_voice', auto: 'orbita_tts_auto' }
const st = { id: null, status: 'idle', error: '' }   // status: idle | loading | playing
const subs = new Set()
let ac = null, audio = null, url = null, seq = 0
const autoDone = new Set()

const emit = () => subs.forEach(f => f())
const set = (p) => { Object.assign(st, p); emit() }
const lsGet = (k) => { try { return localStorage.getItem(k) } catch { return null } }
const lsSet = (k, v) => { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v) } catch { /* sem storage */ } }

export const ttsPrefs = {
  consent: () => lsGet(LS.consent) === '1',
  setConsent: (v) => { lsSet(LS.consent, v ? '1' : null); emit() },
  voice: () => lsGet(LS.voice) || 'pt-BR-FranciscaNeural',
  setVoice: (v) => { lsSet(LS.voice, v); emit() },
  auto: () => lsGet(LS.auto) === '1',                   // desligada por padrão
  setAuto: (v) => { lsSet(LS.auto, v ? '1' : null); emit() },
}
export const ttsSubscribe = (f) => { subs.add(f); return () => subs.delete(f) }
export const ttsState = () => st
export const ttsClaimAuto = (key) => { if (autoDone.has(key)) return false; autoDone.add(key); return true }

function cleanup() {
  if (audio) { audio.onended = audio.onerror = null; try { audio.pause() } catch { /* ok */ } audio.removeAttribute('src'); audio = null }
  if (url) { URL.revokeObjectURL(url); url = null }
}

export function ttsStop() {
  const had = st.id != null
  seq++
  if (ac) { ac.abort(); ac = null }
  const id = st.id
  cleanup()
  set({ id: null, status: 'idle', error: '' })
  if (had) api('/api/tts/cancel', { id }, { noRetry: true, timeout: 5000 }).catch(() => {})
}

export async function ttsSpeak(id, text) {
  ttsStop()
  const my = seq
  ac = new AbortController()
  set({ id, status: 'loading', error: '' })
  try {
    const res = await api('/api/tts/speak', { id, text, voice: ttsPrefs.voice(), consent: ttsPrefs.consent() },
      { noRetry: true, timeout: 45000, signal: ac.signal })
    if (my !== seq) return
    if (!res.ok) {
      let msg = 'Falha na leitura em voz alta.'
      try { msg = (await res.json()).error || msg } catch { /* corpo não-JSON */ }
      return set({ id: null, status: 'idle', error: msg })
    }
    const blob = await res.blob()
    if (my !== seq) return
    url = URL.createObjectURL(blob)
    audio = new Audio(url)
    audio.onended = () => { if (my === seq) { cleanup(); set({ id: null, status: 'idle' }) } }
    audio.onerror = () => { if (my === seq) { cleanup(); set({ id: null, status: 'idle', error: 'Não foi possível tocar o áudio.' }) } }
    set({ status: 'playing' })
    await audio.play()
  } catch (e) {
    if (my !== seq) return
    cleanup()
    set({ id: null, status: 'idle', error: e?.name === 'AbortError' ? '' : 'Sem conexão com o serviço de voz.' })
  }
}

// Esc para o áudio (e só isso: não deixa o Esc seguir adiante e interromper a execução).
if (typeof window !== 'undefined') {
  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && st.id != null) { ttsStop(); e.stopPropagation(); e.preventDefault() }
  }, true)
}
