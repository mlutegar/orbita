// Rode com:  node src/utils/remoteUpdate.test.mjs
import assert from 'node:assert'
import { viewState, reconnectDelay, isStaleFrontend, describeAccess, blockedReason, activityText, stepIndex, STEPS, randomId, RECONNECT_GIVE_UP_MS } from './remoteUpdate.js'

const op = (state, extra = {}) => ({ id: 'u1', version: '0.2.0-rc19', state, ...extra })
// estados reais
for (const s of ['waiting_runs', 'verifying_signature', 'downloading', 'verifying_integrity', 'installing', 'restarting', 'done', 'failed'])
  assert.equal(viewState(op(s), { runningVersion: '0.2.0-rc19' }).state, s)
// porcentagem só no download e nunca inventada
assert.equal(viewState(op('downloading', { progress: 0.42 })).progress, 0.42)
assert.equal(viewState(op('downloading')).progress, null)
assert.equal(viewState(op('installing', { progress: 1 })).progress, null)
assert.equal(viewState(op('downloading', { progress: 7 })).progress, 1)
// desconexão esperada durante reinício: "reconectando", nunca sucesso
const r = viewState(op('restarting'), { offline: true, since: 1000, now: 2000 })
assert.equal(r.state, 'reconnecting'); assert.ok(r.expectedDisconnect)
// reconectou mas o servidor ainda diz restarting/versão antiga: não é sucesso
assert.notEqual(viewState(op('restarting'), { offline: false }).state, 'done')
// done com versão diferente da do alvo => falha
assert.equal(viewState(op('done'), { runningVersion: '0.2.0-rc18' }).state, 'failed')
// desiste depois do limite
assert.equal(viewState(op('restarting'), { offline: true, since: 1, now: 2 + RECONNECT_GIVE_UP_MS }).gaveUp, true)
// offline fora do reinício não vira "reconectando"
assert.equal(viewState(op('waiting_runs'), { offline: true }).state, 'waiting_runs')
assert.equal(viewState(null).state, 'idle')
// backoff
assert.deepEqual([0, 1, 2, 10].map(reconnectDelay), [1000, 2000, 3000, 5000])
// PWA/cache antigo
assert.ok(isStaleFrontend('0.2.0-rc16', '0.2.0-rc18'))
assert.ok(!isStaleFrontend('0.2.0-rc18', '0.2.0-rc18'))
assert.ok(!isStaleFrontend('dev', '0.2.0-rc18') && !isStaleFrontend('', '0.2.0-rc18'))
// acesso
assert.match(describeAccess('100.118.191.64'), /^Tailscale/)
assert.match(describeAccess('pc.tail1234.ts.net', true), /Tailscale · PWA/)
assert.match(describeAccess('192.168.1.3'), /^Rede local/)
assert.match(describeAccess('orbita.exemplo.com'), /^Internet/)
assert.match(describeAccess('127.0.0.1'), /^Neste computador/)
// bloqueios
assert.match(blockedReason({ supported: false, unsupported_reason: 'VPS' }), /VPS/)
assert.match(blockedReason({ supported: true, enabled: false }), /desativada/)
assert.match(blockedReason({ supported: true, enabled: true, account_required: true }), /administrador/)
assert.equal(blockedReason({ supported: true, enabled: true }), '')
assert.match(activityText({ known: false }), /nada será instalado/)
assert.equal(activityText({ known: true, idle: true }), '')
assert.match(activityText({ known: true, idle: false, reasons: ['1 aba'] }), /1 aba/)
assert.ok(stepIndex('downloading') > stepIndex('verifying_signature') && stepIndex('done') === STEPS.length - 1)
assert.notEqual(randomId(), randomId()); assert.equal(randomId().length, 32)
console.log('ok: remoteUpdate (estados reais, reconexão sem falso sucesso, PWA, acesso)')
