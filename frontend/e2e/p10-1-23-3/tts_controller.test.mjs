// P10.1.23.3 — controlador de voz: parar, alternar entre respostas/abas sem sobreposição, auto 1x, erro de rede.
// Roda com: node e2e/p10-1-23-3/tts_controller.test.mjs  (empacota src/utils/tts.js com esbuild; sem rede, sem navegador)
import { build } from 'esbuild'
import assert from 'node:assert/strict'
import { pathToFileURL } from 'node:url'
import path from 'node:path'
import fs from 'node:fs'
import os from 'node:os'

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'tts-test-'))
const out = path.join(dir, 'tts.mjs')
await build({ entryPoints: ['src/utils/tts.js'], bundle: true, format: 'esm', outfile: out, logLevel: 'error',
  plugins: [{ name: 'stub-api', setup(b) { b.onResolve({ filter: /\/api$/ }, () => ({ path: 'api', namespace: 'stub' })); b.onLoad({ filter: /.*/, namespace: 'stub' }, () => ({ contents: 'export const api = (...a) => globalThis.__api(...a)' })) } }] })

const store = new Map()
globalThis.localStorage = { getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)), removeItem: k => store.delete(k) }
let keyH = null
globalThis.window = { addEventListener: (t, f) => { if (t === 'keydown') keyH = f } }
URL.createObjectURL = () => 'blob:x' + Math.random(); const revoked = []; URL.revokeObjectURL = u => revoked.push(u)
const players = []
globalThis.Audio = class { constructor(u) { this.src = u; this.paused = false; players.push(this) } play() { return Promise.resolve() } pause() { this.paused = true } removeAttribute() {} }
const calls = []; let mode = 'ok'
globalThis.__api = (p, body, o) => {
  calls.push([p, body])
  if (p.endsWith('/cancel')) return Promise.resolve({ ok: true })
  if (mode === 'net') return Promise.reject(new TypeError('fetch failed'))
  return new Promise((res, rej) => {
    o.signal?.addEventListener('abort', () => rej(Object.assign(new Error('abort'), { name: 'AbortError' })))
    if (mode === 'ok') setTimeout(() => res({ ok: true, blob: async () => new Blob(['mp3']) }), 10)
  })
}
const t = await import(pathToFileURL(out).href)
const wait = ms => new Promise(r => setTimeout(r, ms))

// consentimento e auto: desligados por padrão
assert.equal(t.ttsPrefs.consent(), false); assert.equal(t.ttsPrefs.auto(), false)
t.ttsPrefs.setConsent(true)

// 1) fala A, depois B (outra aba): A é cancelada, só um player ativo
t.ttsSpeak('tab:a:1', 'olá'); await wait(30)
assert.equal(t.ttsState().id, 'tab:a:1'); assert.equal(t.ttsState().status, 'playing')
t.ttsSpeak('tab:b:1', 'tchau'); await wait(30)
assert.equal(t.ttsState().id, 'tab:b:1')
assert.equal(players.filter(p => !p.paused).length, 1, 'sem sobreposição')
assert.ok(calls.some(c => c[0] === '/api/tts/cancel' && c[1].id === 'tab:a:1'), 'cancelou a síntese de A no servidor')

// 2) Esc para e não deixa o evento seguir
let stopped = false; t.ttsSpeak('tab:b:2', 'x'); await wait(2)
keyH({ key: 'Escape', stopPropagation() { stopped = true }, preventDefault() {} })
assert.equal(t.ttsState().status, 'idle'); assert.ok(stopped); await wait(30)
assert.equal(players.filter(p => !p.paused).length, 0, 'nada tocando após Esc (síntese pendente descartada)')
assert.ok(revoked.length >= 1, 'áudio temporário liberado')
let n = 0; keyH({ key: 'Escape', stopPropagation() { n++ }, preventDefault() {} }); assert.equal(n, 0, 'Esc ocioso passa adiante (interromper execução continua valendo)')

// 3) auto só 1x por id (reconexão não duplica)
assert.equal(t.ttsClaimAuto('ob:9'), true); assert.equal(t.ttsClaimAuto('ob:9'), false)

// 4) erro de rede: volta a idle com mensagem, sem player
mode = 'net'; await t.ttsSpeak('tab:c:1', 'y')
assert.equal(t.ttsState().status, 'idle'); assert.match(t.ttsState().error, /Sem conexão/)
// 5) resposta longa em 3 trechos: toca em sequência, pede partes 0,1,2 e termina em idle
globalThis.Audio = class { constructor(u) { this.src = u; players.push(this) } play() { setTimeout(() => this.onended?.(), 5); return Promise.resolve() } pause() {} removeAttribute() {} }
const before = calls.length; mode = 'multi'
globalThis.__api = (p, body, o) => { calls.push([p, body]); return Promise.resolve({ ok: true, headers: { get: () => '3' }, blob: async () => new Blob(['mp3']) }) }
await t.ttsSpeak('tab:d:1', 'longo')
assert.deepEqual(calls.slice(before).map(c => c[1].part), [0, 1, 2]); assert.equal(t.ttsState().status, 'idle'); assert.equal(t.ttsState().error, '')
// 6) timeout do cliente (AbortError sem ação do usuário) mostra mensagem, não fica mudo
globalThis.__api = () => Promise.reject(Object.assign(new Error('abort'), { name: 'AbortError' }))
await t.ttsSpeak('tab:e:1', 'z'); assert.match(t.ttsState().error, /demorou demais/)
fs.rmSync(dir, { recursive: true, force: true })
console.log('OK tts_controller')
