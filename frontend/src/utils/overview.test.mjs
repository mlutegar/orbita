import test from 'node:test'
import assert from 'node:assert/strict'
import { plainText, lastReply, tabState, selectTabs, projectLabel } from './overview.js'

test('plainText remove markdown cru', () => {
  assert.equal(plainText('**Pronto!** Veja `foo.py` e [docs](http://x)'), 'Pronto! Veja foo.py e docs')
  assert.equal(plainText('## Título\n- item um\n- item *dois*'), 'Título item um item dois')
  assert.ok(!plainText('a **b** c').includes('*'))
})
test('lastReply pega a última mensagem com texto', () => {
  const tab = { items: [{ type: 'assistant', text: '**ok**' }, { type: 'tool', name: 'x' }] }
  assert.equal(lastReply(tab), 'ok')
})
test('tabState', () => {
  assert.equal(tabState({ permId: 1 }), 'waiting')
  assert.equal(tabState({ busy: true }), 'working')
  assert.equal(tabState({ items: [{ type: 'error', text: 'x' }] }), 'error')
  assert.equal(tabState({ items: [] }), 'done')
})
test('selectTabs: filtro, busca e ordenação', () => {
  const tabs = {
    a: { name: 'alfa', path: 'C:/p/alfa', busy: true, items: [] },
    b: { name: 'beta', path: 'C:/p/Beta', items: [{ type: 'assistant', text: 'x', ts: 50 }], bgTasks: [{ status: 'running', started: 90 }] },
    c: { name: 'gama', path: 'C:/p/g', items: [{ type: 'assistant', text: 'x', ts: 10 }] },
  }
  const keys = ['a', 'b', 'c']
  assert.deepEqual(selectTabs(keys, tabs, { filter: 'working' }), ['a'])
  assert.deepEqual(selectTabs(keys, tabs, { filter: 'bg' }), ['b'])
  assert.deepEqual(selectTabs(keys, tabs, { filter: 'done' }), ['b', 'c'])
  assert.deepEqual(selectTabs(keys, tabs, { query: 'BET' }), ['b'])
  assert.deepEqual(selectTabs(keys, tabs, { sort: 'recent' }), ['b', 'c', 'a'])
  assert.equal(projectLabel({ path: 'C:\\x\\meu_proj\\' }), 'meu_proj')
})
