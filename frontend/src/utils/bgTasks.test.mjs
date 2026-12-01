import test from 'node:test'
import assert from 'node:assert/strict'
import { formatElapsed, mergeBgTask, finishedSince } from './bgTasks.js'

test('formatElapsed', () => {
  assert.equal(formatElapsed(5.9), '5s')
  assert.equal(formatElapsed(65), '1min 5s')
  assert.equal(formatElapsed(3725), '1h 2min')
  assert.equal(formatElapsed(-3), '0s')
})

test('mergeBgTask: início, saída parcial/atualização e fim', () => {
  let list = mergeBgTask([], { id: 'a', status: 'running' })
  list = mergeBgTask(list, { id: 'b', status: 'running' })
  list = mergeBgTask(list, { id: 'a', status: 'completed', exit_code: 0 })
  assert.equal(list.length, 2)
  assert.equal(list[0].status, 'completed')
  assert.equal(list[0].exit_code, 0)
})

test('finishedSince detecta término (e parada)', () => {
  const prev = { a: 'running', b: 'running', c: 'completed' }
  const now = [{ id: 'a', status: 'completed' }, { id: 'b', status: 'running' }, { id: 'c', status: 'completed' }, { id: 'd', status: 'stopped' }]
  assert.deepEqual(finishedSince(prev, now).map(t => t.id), ['a'])
})
