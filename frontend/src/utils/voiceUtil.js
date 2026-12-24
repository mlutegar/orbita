// P10.1.13 — utilidades puras do ditado (sem React, testáveis em node).

export const MAX_RECORD_S = 300           // espelha MAX_SECONDS do servidor
export const AUDIO_EXT = /\.(wav|mp3|m4a|mp4|aac|ogg|oga|opus|webm|flac)$/i
/** Arrastar/soltar: só áudio inequívoco (MP3, OGG, WAV, M4A, WebM, FLAC...) vira transcrição; o resto segue como anexo. */
export const isAudioDrop = (f) => !!f && (/^audio\//.test(f.type || '') || /\.(wav|mp3|m4a|aac|ogg|oga|opus|flac)$/i.test(f.name || ''))
export const MIME_CANDIDATES = ['audio/webm;codecs=opus', 'audio/mp4', 'audio/webm', 'audio/ogg;codecs=opus']

/** Primeiro formato que o runtime grava (Chrome/WebView2: webm/opus; Safari/WKWebView: mp4/aac). '' = deixar o padrão. */
export function pickMime(MR = (typeof MediaRecorder !== 'undefined' ? MediaRecorder : null)) {
  if (!MR || typeof MR.isTypeSupported !== 'function') return ''
  return MIME_CANDIDATES.find(m => { try { return MR.isTypeSupported(m) } catch { return false } }) || ''
}

/** { ok, reason, code }: code = insecure | no_media | no_recorder. Só detecta; nunca pede permissão. */
export function voiceSupport(env = globalThis) {
  const nav = env.navigator
  const secure = env.isSecureContext !== false
  if (!secure) return { ok: false, code: 'insecure', reason: 'O navegador só libera o microfone em conexão segura (HTTPS ou localhost). Esta página está em HTTP (por exemplo, via Tailscale sem HTTPS).' }
  if (!nav?.mediaDevices?.getUserMedia) return { ok: false, code: 'no_media', reason: 'Este navegador não oferece acesso ao microfone.' }
  if (!env.MediaRecorder) return { ok: false, code: 'no_recorder', reason: 'Este navegador não sabe gravar áudio (MediaRecorder ausente).' }
  return { ok: true, code: '', reason: '' }
}

export function fmtDur(s) {
  const n = Math.max(0, Math.floor(s || 0))
  return `${Math.floor(n / 60)}:${String(n % 60).padStart(2, '0')}`
}

/** Mono float32 -> WAV PCM16 (ArrayBuffer). */
export function encodeWav(samples, rate = 16000) {
  const n = samples.length
  const buf = new ArrayBuffer(44 + n * 2)
  const v = new DataView(buf)
  const w = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)) }
  w(0, 'RIFF'); v.setUint32(4, 36 + n * 2, true); w(8, 'WAVE'); w(12, 'fmt ')
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true)
  v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true)
  w(36, 'data'); v.setUint32(40, n * 2, true)
  for (let i = 0; i < n; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]))
    v.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true)
  }
  return buf
}

/** Reamostragem linear (usada quando o OfflineAudioContext não aceita 16 kHz). */
export function resampleLinear(a, from, to = 16000) {
  if (from === to || !a.length) return a
  const m = Math.floor(a.length * to / from)
  const out = new Float32Array(m)
  for (let i = 0; i < m; i++) {
    const p = i * (a.length - 1) / Math.max(1, m - 1)
    const i0 = Math.floor(p), i1 = Math.min(a.length - 1, i0 + 1)
    out[i] = a[i0] + (a[i1] - a[i0]) * (p - i0)
  }
  return out
}

/** Blob de áudio (webm/mp4/ogg/wav…) -> Blob WAV 16 kHz mono, decodificado NO navegador (o servidor não precisa de ffmpeg). */
export async function blobToWav16k(blob, env = globalThis) {
  const Ctx = env.AudioContext || env.webkitAudioContext
  if (!Ctx) throw new Error('decode_unsupported')
  const ctx = new Ctx()
  try {
    const ab = await blob.arrayBuffer()
    const dec = await new Promise((res, rej) => { const p = ctx.decodeAudioData(ab, res, rej); if (p && p.catch) p.catch(rej) })
    const ch = dec.numberOfChannels
    const mono = new Float32Array(dec.length)
    for (let c = 0; c < ch; c++) { const d = dec.getChannelData(c); for (let i = 0; i < d.length; i++) mono[i] += d[i] / ch }
    return new Blob([encodeWav(resampleLinear(mono, dec.sampleRate, 16000), 16000)], { type: 'audio/wav' })
  } finally { try { await ctx.close() } catch { /* já fechado */ } }
}

/** Insere `ins` no rascunho sem perder nada. caret fora do texto atual (ele mudou) -> anexa ao fim. */
export function insertAtCaret(prev, ins, caret) {
  const add = (ins || '').trim()
  if (!add) return { text: prev, start: prev.length, end: prev.length }
  const at = Number.isInteger(caret) && caret >= 0 && caret <= prev.length ? caret : prev.length
  const before = prev.slice(0, at), after = prev.slice(at)
  const pre = before && !/\s$/.test(before) ? ' ' : ''
  const post = after && !/^[\s.,;:!?]/.test(after) ? ' ' : ''
  const text = before + pre + add + post + after
  const start = before.length + pre.length
  return { text, start, end: start + add.length }
}

/** Troca o trecho ditado (ajustado) pelo original, só se ele ainda estiver intacto no texto. */
export function swapSegment(text, adjusted, original) {
  const i = adjusted ? text.indexOf(adjusted) : -1
  return i < 0 ? null : text.slice(0, i) + original + text.slice(i + adjusted.length)
}

export const VOICE_ERRORS = {
  NotAllowedError: 'Permissão de microfone negada. Libere o microfone nas configurações do navegador/aplicativo e tente de novo.',
  SecurityError: 'Permissão de microfone negada. Libere o microfone nas configurações do navegador/aplicativo e tente de novo.',
  NotFoundError: 'Nenhum microfone encontrado. Conecte um microfone ou fone e tente de novo.',
  NotReadableError: 'O microfone está em uso por outro aplicativo.',
  OverconstrainedError: 'O microfone escolhido não está disponível.',
}
export const voiceErrorText = (e) => VOICE_ERRORS[e?.name] || 'Não foi possível usar o microfone.'

/** P10.1.13.5 — categoria do erro de captura: 'denied' (usuário/sistema negou) | 'capture' (sem mic, em uso, falha). Contexto inseguro é 'insecure' (voiceSupport). */
export const voiceErrorCode = (e) => (e?.name === 'NotAllowedError' || e?.name === 'SecurityError') ? 'denied' : 'capture'

/** Destino do botão "Abrir em HTTPS". Só aceita o que o SERVIDOR validou (state 'ready', https, host == DNS da máquina,
 *  porta == porta do Serve). Nunca usa o host da página atual; leva só o caminho (sem query/hash: não vaza token). */
export function httpsTarget(info, loc = globalThis.location) {
  try {
    if (!info || info.state !== 'ready' || !info.https_url || !info.dns) return ''
    const u = new URL(info.https_url)
    if (u.protocol !== 'https:' || u.username || u.password || u.hostname.toLowerCase() !== String(info.dns).toLowerCase()) return ''
    if ((Number(u.port) || 443) !== Number(info.https_port || 443)) return ''
    if (loc && loc.protocol === 'https:' && loc.host.toLowerCase() === u.host.toLowerCase()) return ''   // já está nele
    const path = loc && typeof loc.pathname === 'string' && loc.pathname.startsWith('/') && !loc.pathname.startsWith('//') ? loc.pathname : '/'
    return `${u.origin}${path}`
  } catch { return '' }
}
