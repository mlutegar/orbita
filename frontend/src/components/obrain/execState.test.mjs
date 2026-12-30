import assert from 'node:assert/strict'
import { deriveExecState, isActiveState, fmtElapsed, elapsedOf, itemsOfRun, visibleEvents, lastActivity, STATE_TEXT } from './execState.js'

const run = (o = {}) => ({ id: 'run_1', state: 'sent', outcome: null, created_at: 100, ...o })
// desfecho persistido sempre vence o evento ao vivo
assert.equal(deriveExecState(run({ outcome: 'done' }), { state: 'running' }, null), 'completed')
assert.equal(deriveExecState(run({ outcome: 'failed' }), { state: 'done' }, null), 'failed')
assert.equal(deriveExecState(run({ outcome: 'cancelled' }), null, null), 'cancelled')
assert.equal(deriveExecState(run({ outcome: 'unknown' }), null, null), 'unknown')
// ao vivo
assert.equal(deriveExecState(run(), { state: 'queued' }, null), 'waiting')
assert.equal(deriveExecState(run(), { state: 'received' }, null), 'starting')
assert.equal(deriveExecState(run(), { state: 'running' }, { busy: true }), 'running')
assert.equal(deriveExecState(run(), { state: 'waiting_tool' }, {}), 'waiting_tool')
assert.equal(deriveExecState(run(), { state: 'waiting_tool' }, { permId: 'x' }), 'waiting_auth')
assert.equal(deriveExecState(run(), { state: 'running' }, {}, { interrupting: true }), 'interrupting')
assert.equal(deriveExecState(run(), { state: 'disconnected' }, {}), 'lost')
assert.equal(deriveExecState(run(), { state: 'done' }, {}), 'completed')   // evento ao vivo chegou antes do registro
assert.equal(deriveExecState(run({ state: 'opened' }), null, null), 'prepared')   // P10.1.45: não enviada nunca é "Iniciando"
assert.equal(deriveExecState(run({ state: 'sent', real: { state: 'waiting_bg' } }), { state: 'done' }, {}), 'waiting_bg')   // turno acabou, trabalho pendente
assert.equal(deriveExecState(run({ state: 'sent', real: { state: 'waiting_bg' } }), null, { busy: true }), 'running')
assert.ok(isActiveState('waiting_bg'))
assert.equal(deriveExecState(run({ state: 'failed' }), null, null), 'failed')
assert.equal(deriveExecState(null, null, null), 'unknown')
// "concluído" é do processo, nunca "sucesso"
assert.match(STATE_TEXT.completed, /Processo/)
assert.ok(isActiveState('running') && !isActiveState('completed') && !isActiveState('unknown'))
// tempo
assert.equal(fmtElapsed(5), '5s'); assert.equal(fmtElapsed(125), '2min 05s'); assert.equal(fmtElapsed(3720), '1h 02min'); assert.equal(fmtElapsed(NaN), '—')
assert.equal(elapsedOf(run({ outcome: 'done', duration_s: 42 }), 999999), 42)
assert.equal(elapsedOf(run({ started_at: 100 }), 160000), 60)
// eventos: só o trecho da execução; ferramenta sem argumentos
const items = [
  { type: 'user', text: 'antes', msg_id: 'm_x' }, { type: 'assistant', text: 'resposta antiga' },
  { type: 'user', text: 'prompt', msg_id: 'run_1' },
  { type: 'assistant', text: 'Olá **mundo**' },
  { type: 'tool', name: 'Bash', summary: 'curl -H "Authorization: Bearer SEGREDO" x' },
  { type: 'tool', name: 'Edit', summary: 'C:/p/src/App.jsx', file_path: 'C:/p/src/App.jsx' },
  { type: 'result_out', text: 'saída bruta com segredo' },
  { type: 'user', text: 'depois', msg_id: 'm_y' }, { type: 'assistant', text: 'outra execução' },
]
const mine = itemsOfRun(items, 'run_1')
assert.equal(mine.length, 4)
const ev = visibleEvents(mine)
assert.deepEqual(ev.map(e => e.kind), ['text', 'tool', 'tool'])
assert.equal(ev[1].text, 'Bash'); assert.equal(ev[2].text, 'Edit · App.jsx')
assert.ok(!JSON.stringify(ev).includes('SEGREDO') && !JSON.stringify(ev).includes('saída bruta'))
assert.equal(itemsOfRun(items, 'run_inexistente').length, 0)
assert.equal(lastActivity(mine), 'Ferramenta: Edit')
console.log('execState: ok')

// ── P10.1.33: fonte única — o servidor (`run.real`) decide interrompido/parado/excluído; atividade ao vivo vence ──
import { viewText, lifecycleOf, pendenciesOf, LIFE_TEXT } from './execState.js'
const real = (state, label, extra = {}) => ({ state, label, reason: 'motivo', can_resume: true, can_recover: true, ...extra })
const irun = (o = {}) => run({ outcome: 'unknown', real: real('interrupted', 'Interrompido · recuperável'), ...o })
assert.equal(deriveExecState(irun(), null, null), 'interrupted')
assert.equal(deriveExecState(irun({ outcome: null }), null, { busy: false }), 'interrupted')
assert.equal(deriveExecState(irun({ real: real('stopped', 'Parado') }), null, null), 'stopped')
assert.equal(deriveExecState(run({ real: real('deleted', 'Excluído') }), null, null), 'deleted')
assert.equal(deriveExecState(irun(), { state: 'running' }, { busy: true }), 'running')          // retomada em curso: ao vivo vence
assert.equal(deriveExecState(run({ outcome: 'unknown' }), null, null), 'unknown')               // sem real: comportamento antigo
assert.equal(viewText(irun(), 'interrupted'), 'Interrompido · recuperável')
assert.equal(viewText(run({ outcome: 'done', real: real('completed', 'Concluído com relatório · recuperado (pode estar incompleto)') }), 'completed'), 'Concluído com relatório · recuperado (pode estar incompleto)')
assert.equal(viewText(run({ outcome: 'unknown' }), 'unknown'), 'Desconhecido')
assert.doesNotMatch(Object.values(STATE_TEXT).join('|'), /missing/i)
const lf = lifecycleOf({ status: 'sent' }, [irun()], () => null, () => null)
assert.equal(lf.key, 'interrupted'); assert.equal(lf.label, 'Interrompido · recuperável')
assert.equal(lifecycleOf({}, [run({ outcome: 'unknown' })]).label, 'Desconhecido')
assert.ok(pendenciesOf({}, [irun()], lf).includes('motivo'))
assert.ok(LIFE_TEXT.interrupted && LIFE_TEXT.stopped && LIFE_TEXT.deleted)
