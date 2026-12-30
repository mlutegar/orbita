import test from 'node:test'
import assert from 'node:assert/strict'
import { splitPending, splitFollowups } from './pendingState.js'

const p = (code, status = 'draft', archived = 0) => ({ code, status, archived })
const run = (code, o) => ({ code, state: 'failed', tab_key: null, outcome: null, ...o })

test('quais prompts entram na faixa', () => {
  const prompts = [p('P1'), p('P2'), p('P3', 'sent'), p('P4', 'sent'), p('P5', 'draft', 1), p('P6'), p('P7'), p('P8', 'done'), p('P9'), p('P10')]
  const runs = [
    run('P2'),                                                         // falhou antes da aba
    run('P3', { state: 'completed', tab_key: 'k', outcome: 'completed' }),
    run('P4', { state: 'sent', tab_key: 'k' }),                        // interrompido-recuperável
    run('P6', { state: 'prepared' }),                                  // abrindo agora
    run('P7', { state: 'opened', tab_key: 'k' }),                      // a aba chegou a abrir
    run('P9', { state: 'cancelled' }),                                 // cancelado antes da aba: nunca executou
    run('P10', { closed_at: 1 }),                                      // encerrado pelo usuário
  ]
  const r = splitPending(prompts, runs)
  assert.deepEqual(r.pending.map(x => [x.prompt.code, x.failed]), [['P1', false], ['P2', true], ['P9', false]])
  assert.deepEqual(r.archived.map(x => x.code), ['P5'])
})

test('quais continuações entram na faixa', () => {
  const e = (key, o) => ({ key, project: 'a', hasTarget: true, unsent: true, sessionOpen: true, ...o })
  const list = [e('nova'), e('enviada', { unsent: false }), e('dispensada'), e('encerrada', { sessionOpen: false }),
    e('sem-destino', { hasTarget: false }), e('outro-projeto', { project: 'b' }), e('dispensada-enviada', { unsent: false })]
  const r = splitFollowups(list, new Set(['dispensada', 'dispensada-enviada']), 'a')
  assert.deepEqual(r.pending.map(x => x.key), ['nova'])
  assert.deepEqual(r.archived.map(x => x.key), ['dispensada'])
})
