import assert from 'node:assert/strict'
import { autoAllowed, autoCandidates, closeCandidates, groupDecisions, attentionCount } from './orchState.js'

const cfg = (o = {}) => ({ auto_answer: true, auto_close: false, paused: false, auth_active: true, ...o })
assert.equal(autoAllowed(cfg()), true)
assert.equal(autoAllowed(cfg({ auto_answer: false })), false)       // padrão manual
assert.equal(autoAllowed(cfg({ auth_active: false })), false)       // sem autorização vigente
assert.equal(autoAllowed(cfg({ paused: true })), false)             // pausada
assert.equal(autoAllowed(null), false)

const d = (o = {}) => ({ id: 'd1', status: 'proposed', action: 'answer', auto_eligible: true, question_id: 'q1', stale: false, ...o })
const inv = (o = {}) => ({ cfg: cfg(), questions: [{ id: 'q1', answered: false }], items: [], decisions: [], ...o })
assert.equal(autoCandidates(inv(), [d()]).length, 1)
assert.equal(autoCandidates(inv(), [d({ action: 'ask_user' })]).length, 0)
assert.equal(autoCandidates(inv(), [d({ auto_eligible: false })]).length, 0)
assert.equal(autoCandidates(inv(), [d({ stale: true })]).length, 0)
assert.equal(autoCandidates(inv(), [d({ status: 'prepared' })]).length, 0)
assert.equal(autoCandidates(inv({ questions: [{ id: 'q1', answered: true }] }), [d()]).length, 0)
assert.equal(autoCandidates(inv({ cfg: cfg({ paused: true }) }), [d()]).length, 0)

const it = (o = {}) => ({ code: 'P1', life: 'done', run: { closed: false, report_state: 'analyzed' }, ...o })
assert.equal(closeCandidates(inv({ cfg: cfg({ auto_close: true }), items: [it()] })).length, 1)
assert.equal(closeCandidates(inv({ items: [it()] })).length, 0)                                   // auto_close desligado
assert.equal(closeCandidates(inv({ cfg: cfg({ auto_close: true }), items: [it({ life: 'running' })] })).length, 0)
assert.equal(closeCandidates(inv({ cfg: cfg({ auto_close: true }), items: [it({ run: { closed: false, report_state: 'pending_review' } })] })).length, 0)
assert.deepEqual(groupDecisions({ decisions: [{ id: 'd1', question_id: 'q1' }, { id: 'd2' }] }), { q1: { id: 'd1', question_id: 'q1' } })
assert.equal(attentionCount(inv({ items: [it({ life: 'report_ready' })] })), 2)
console.log('orchState ok')
