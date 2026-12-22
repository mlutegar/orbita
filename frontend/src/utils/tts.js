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

// O serviço sintetiza ~em tempo real: a resposta é pedida em trechos (parte 0, 1, 2...). O primeiro toca em
// poucos segundos e o seguinte é buscado enquanto o atual toca. Nunca fica "preparando" sem prazo (45 s/trecho).
async function fetchPart(id, text, part, my) {
  const res = await api('/api/tts/speak', { id, text, part, voice: ttsPrefs.voice(), consent: ttsPrefs.consent() },
    { noRetry: true, timeout: 45000, signal: ac.signal })
  if (my !== seq) return null
  if (!res.ok) {
    let msg = 'Falha na leitura em voz alta.'
    try { msg = (await res.json()).error || msg } catch { /* corpo não-JSON */ }
    throw Object.assign(new Error(msg), { friendly: true })
  }
  const total = Number(res.headers?.get?.('X-Tts-Parts')) || 1
  const blob = await res.blob()
  return my !== seq ? null : { blob, total }
}

function playBlob(blob, my) {
  return new Promise((resolve, reject) => {
    if (url) { URL.revokeObjectURL(url); url = null }
    url = URL.createObjectURL(blob)
    audio = new Audio(url)
    audio.onended = () => resolve()
    audio.onerror = () => reject(Object.assign(new Error('Não foi possível tocar o áudio.'), { friendly: true }))
    set({ status: 'playing' })
    audio.play().catch(e => reject(Object.assign(new Error(
      e?.name === 'NotAllowedError' ? 'O navegador bloqueou a reprodução automática. Clique em Ouvir.' : 'Não foi possível tocar o áudio.'), { friendly: true })))
  })
}

export async function ttsSpeak(id, text) {
  ttsStop()
  const my = seq
  ac = new AbortController()
  set({ id, status: 'loading', error: '' })
  try {
    let cur = await fetchPart(id, text, 0, my)
    if (!cur) return
    const total = cur.total
    for (let i = 0; i < total; i++) {
      // pré-busca do próximo trecho durante a reprodução deste (erro dele só aparece quando for a vez dele)
      const next = i + 1 < total ? fetchPart(id, text, i + 1, my).then(v => ({ v }), e => ({ e })) : null
      await playBlob(cur.blob, my)
      if (my !== seq) return
      if (!next) break
      set({ status: 'loading' })
      const r = await next
      if (my !== seq) return
      if (r.e) throw r.e
      if (!r.v) return
      cur = r.v
    }
    if (my === seq) { cleanup(); set({ id: null, status: 'idle' }) }
  } catch (e) {
    if (my !== seq) return
    cleanup()
    const msg = e?.friendly ? e.message
      : e?.name === 'AbortError' ? 'O serviço de voz demorou demais. Tente novamente.'
      : 'Sem conexão com o serviço de voz.'
    set({ id: null, status: 'idle', error: msg })
  }
}

// Esc para o áudio (e só isso: não deixa o Esc seguir adiante e interromper a execução).
if (typeof window !== 'undefined') {
  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && st.id != null) { ttsStop(); e.stopPropagation(); e.preventDefault() }
  }, true)
}
