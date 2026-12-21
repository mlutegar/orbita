import test from 'node:test'
import assert from 'node:assert/strict'
import { pickMime, voiceSupport, fmtDur, encodeWav, resampleLinear, insertAtCaret, swapSegment, voiceErrorText } from './voiceUtil.js'

test('pickMime escolhe o primeiro suportado (webm no Chrome, mp4 no Safari) e tolera ausência', () => {
  assert.equal(pickMime({ isTypeSupported: m => m.startsWith('audio/webm') }), 'audio/webm;codecs=opus')
  assert.equal(pickMime({ isTypeSupported: m => m === 'audio/mp4' }), 'audio/mp4')
  assert.equal(pickMime({ isTypeSupported: () => false }), '')
  assert.equal(pickMime(null), '')
  assert.equal(pickMime({ isTypeSupported: () => { throw new Error('x') } }), '')
})

test('voiceSupport distingue HTTP inseguro, sem mídia e sem MediaRecorder', () => {
  const nav = { mediaDevices: { getUserMedia() {} } }
  assert.equal(voiceSupport({ isSecureContext: false, navigator: nav, MediaRecorder: class {} }).code, 'insecure')
  assert.equal(voiceSupport({ isSecureContext: true, navigator: {}, MediaRecorder: class {} }).code, 'no_media')
  assert.equal(voiceSupport({ isSecureContext: true, navigator: nav }).code, 'no_recorder')
  assert.equal(voiceSupport({ isSecureContext: true, navigator: nav, MediaRecorder: class {} }).ok, true)
})

test('fmtDur', () => { assert.equal(fmtDur(0), '0:00'); assert.equal(fmtDur(65.9), '1:05'); assert.equal(fmtDur(-3), '0:00') })

test('encodeWav gera cabeçalho RIFF/WAVE PCM16 mono 16k válido', () => {
  const b = encodeWav(new Float32Array([0, 1, -1, 0.5]), 16000)
  const v = new DataView(b)
  assert.equal(String.fromCharCode(v.getUint8(0), v.getUint8(1), v.getUint8(2), v.getUint8(3)), 'RIFF')
  assert.equal(b.byteLength, 44 + 8); assert.equal(v.getUint32(24, true), 16000); assert.equal(v.getUint16(34, true), 16)
  assert.equal(v.getInt16(46, true), 32767); assert.equal(v.getInt16(48, true), -32768)
})

test('resampleLinear 48k -> 16k', () => {
  const a = new Float32Array(48000).fill(0.25)
  const o = resampleLinear(a, 48000, 16000)
  assert.equal(o.length, 16000); assert.ok(Math.abs(o[100] - 0.25) < 1e-6)
  assert.equal(resampleLinear(a, 16000, 16000), a)
})

test('insertAtCaret preserva rascunho e posiciona no cursor ou no fim', () => {
  assert.equal(insertAtCaret('abra o', 'projeto', 6).text, 'abra o projeto')
  assert.equal(insertAtCaret('abra  fim', 'x', 5).text, 'abra x fim')
  assert.equal(insertAtCaret('olá.', 'tudo', 3).text, 'olá tudo.')
  assert.equal(insertAtCaret('texto', 'novo', 99).text, 'texto novo')       // caret inválido -> fim
  assert.equal(insertAtCaret('texto', 'novo', undefined).text, 'texto novo')
  assert.equal(insertAtCaret('', 'só ditado', 0).text, 'só ditado')
  assert.equal(insertAtCaret('mantém', '   ', 2).text, 'mantém')            // vazio não altera
  const r = insertAtCaret('a b', 'XX', 1); assert.equal(r.text.slice(r.start, r.end), 'XX')
})

test('swapSegment só troca se o trecho continua intacto', () => {
  assert.equal(swapSegment('oi Texto ajustado fim', 'Texto ajustado', 'texto original'), 'oi texto original fim')
  assert.equal(swapSegment('editei o trecho', 'Texto ajustado', 'x'), null)
})

test('voiceErrorText traduz permissão negada e cai em mensagem genérica', () => {
  assert.match(voiceErrorText({ name: 'NotAllowedError' }), /Permissão/)
  assert.match(voiceErrorText({ name: 'Outra' }), /Não foi possível/)
})
