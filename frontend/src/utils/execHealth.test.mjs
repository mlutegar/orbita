import assert from 'node:assert/strict'
import { fmtDur, panelMode, headline, cancelLabel, liveValues, CANCEL_STEPS } from './execHealth.js'

assert.equal(fmtDur(8 * 3600 + 120), '8h02min')
assert.equal(fmtDur(125), '2min05s')
assert.equal(fmtDur(40), '40s')
assert.equal(fmtDur(null), '—')
assert.equal(CANCEL_STEPS.length, 7)
assert.equal(cancelLabel('force_available'), 'Encerramento forçado disponível')
assert.equal(panelMode(null), null)
assert.equal(panelMode({ busy: true, status: 'active' }), null)
assert.equal(panelMode({ busy: true, status: 'long_running' }), 'info')
assert.equal(panelMode({ busy: true, status: 'possibly_stuck' }), 'attention')
assert.equal(panelMode({ busy: true, status: 'process_dead' }), 'attention')
assert.equal(panelMode({ busy: true, status: 'active', cancel: { terminal: false, state: 'waiting' } }), 'cancel')
assert.equal(panelMode({ busy: false, status: 'idle', cancel: { terminal: true } }), null)
assert.equal(headline({ status: 'possibly_stuck' }), 'Possível execução travada')
const v = liveValues({ duration_s: 100, idle_s: 50, cancel: { since_s: 10 } }, 1000, 6000)
assert.deepEqual([v.duration, v.idle, v.cancelSince], [105, 55, 15])
import { bgCounts } from './bgTasks.js'
assert.equal(bgCounts([{ status: 'running' }, { status: 'lost' }, { status: 'failed' }, { status: 'completed' }, { status: 'stopped' }]),
  '1 rodando · 1 órfã · 1 com erro · 2 concluídas')
console.log('execHealth.test: ok')
