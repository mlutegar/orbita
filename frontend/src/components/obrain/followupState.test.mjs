import assert from 'node:assert/strict'
import { parseFollowupBlock, followupView, followupActive, followupReturnText, FU_TEXT } from './followupState.js'

// bloco do Brain (mesmo contrato do servidor)
assert.deepEqual(parseFollowupBlock('Prompt: p3\n---\nContinue.\n\n  com recuo\n'), { code: 'P3', runId: null, text: 'Continue.\n\n  com recuo' })
assert.equal(parseFollowupBlock('Prompt: P3\nExecução: run_0123456789abcdef\n---\nx').runId, 'run_0123456789abcdef')
assert.equal(parseFollowupBlock('Prompt: P3\nExecução: lixo\n---\nx').runId, null)
assert.equal(parseFollowupBlock('só texto').code, null)
assert.equal(parseFollowupBlock('só texto').text, 'só texto')

const run = (o = {}) => ({ id: 'run_1', state: 'sent', outcome: null, created_at: 100, kind: 'followup', ...o })
assert.equal(followupView(null, null, null), null)
assert.equal(followupView(run({ state: 'prepared' }), null, null), 'sending')
assert.equal(followupView(run({ state: 'opened' }), null, null), 'sending')
assert.equal(followupView(run({ state: 'failed' }), null, null), 'failed')
assert.equal(followupView(run({ state: 'cancelled' }), null, null), 'cancelled')
assert.equal(followupView(run(), null, { busy: false }), 'sent')            // enviado, ainda sem sinal de execução
assert.equal(followupView(run(), { state: 'queued' }, { busy: true }), 'queued')   // aba ocupada: ficou na fila da aba
assert.equal(followupView(run(), { state: 'running' }, { busy: true }), 'running')
assert.equal(followupView(run(), { state: 'waiting_tool' }, {}), 'waiting_tool')
assert.equal(followupView(run({ outcome: 'done' }), null, null), 'answered')
assert.equal(followupView(run({ outcome: 'failed' }), null, null), 'failed')
assert.ok(followupActive('sending') && followupActive('queued') && !followupActive('answered') && !followupActive('failed'))
assert.ok(Object.keys(FU_TEXT).every(k => FU_TEXT[k]))
// retorno ao Brain
assert.equal(followupReturnText(run()), '')
assert.match(followupReturnText(run({ outcome: 'done', report_state: 'pending_review' })), /confirmação/)
assert.match(followupReturnText(run({ outcome: 'done', report_state: 'analyzed' })), /analisada/)
console.log('followupState ok')
