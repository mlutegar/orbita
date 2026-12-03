import test from 'node:test'
import assert from 'node:assert/strict'
import { isAuthPath, onUnauthorized, notifyUnauthorized, resetUnauthorized, asList } from './authEvents.js'

test('401 dispara o aviso uma única vez (sem loop)', () => {
  resetUnauthorized()
  let n = 0
  const off = onUnauthorized(() => { n++ })
  assert.equal(notifyUnauthorized(), true)
  for (let i = 0; i < 20; i++) assert.equal(notifyUnauthorized(), false)
  assert.equal(n, 1)
  resetUnauthorized()                       // depois de um login ok volta a valer
  assert.equal(notifyUnauthorized(), true)
  assert.equal(n, 2)
  off()
})

test('ouvinte que lança erro não impede os outros nem quebra', () => {
  resetUnauthorized()
  let ok = 0
  const a = onUnauthorized(() => { throw new Error('x') })
  const b = onUnauthorized(() => { ok++ })
  assert.doesNotThrow(() => notifyUnauthorized())
  assert.equal(ok, 1)
  a(); b()
})

test('rotas de auth e setup não contam como sessão expirada', () => {
  assert.equal(isAuthPath('/api/auth/login'), true)
  assert.equal(isAuthPath('/api/auth/me?t='), true)
  assert.equal(isAuthPath('/api/setup/status'), true)
  assert.equal(isAuthPath('/api/projects'), false)
  assert.equal(isAuthPath('/api/ask?t=x'), false)
})

test('asList: corpo de erro 401 vira lista vazia, nunca undefined (.filter)', () => {
  assert.deepEqual(asList(undefined), [])
  assert.deepEqual(asList(null), [])
  assert.deepEqual(asList({ error: 'não autenticado' }.folders), [])
  assert.deepEqual(asList('x'), [])
  assert.deepEqual(asList([1, 2]), [1, 2])
  assert.doesNotThrow(() => asList(undefined).filter(x => x))
})
