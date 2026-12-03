import test from 'node:test'
import assert from 'node:assert/strict'
import { sessionTitle, recentSessions, formatSessionDate } from './emptyChat.js'

test('sessionTitle: uma linha, truncada', () => {
  assert.equal(sessionTitle({ first_msg: 'oi\n\n  tudo bem' }), 'oi tudo bem')
  assert.equal(sessionTitle({ first_msg: 'x'.repeat(100) }).length, 70)
  assert.equal(sessionTitle({}), 'Conversa sem título')
})
test('recentSessions: 3 mais recentes, sem a atual, sem abertas, sem vazias', () => {
  const l = [
    { key: 'a', msg_count: 2, last_active: 10 }, { key: 'b', msg_count: 2, last_active: 40 },
    { key: 'cur', msg_count: 2, last_active: 99 }, { key: 'open', msg_count: 2, last_active: 98, is_open: true },
    { key: 'empty', msg_count: 0, last_active: 97 }, { key: 'c', msg_count: 1, last_active: 30 }, { key: 'd', msg_count: 1, last_active: 20 },
  ]
  assert.deepEqual(recentSessions(l, 'cur').map(s => s.key), ['b', 'c', 'd'])
  assert.deepEqual(recentSessions(null, 'x'), [])
})
test('formatSessionDate', () => {
  const now = new Date(2026, 11, 3, 15, 0).getTime()
  assert.match(formatSessionDate(new Date(2026, 11, 3, 9, 5).getTime() / 1000, now), /^Hoje, /)
  assert.match(formatSessionDate(new Date(2026, 11, 2, 9, 5).getTime() / 1000, now), /^Ontem, /)
  assert.equal(formatSessionDate(0), '')
})
