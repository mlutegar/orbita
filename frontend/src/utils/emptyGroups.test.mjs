// Rode com:  node src/utils/emptyGroups.test.mjs
import assert from 'node:assert/strict'
import { visibleGroupIds } from './emptyGroups.js'

const groups = { a: { id: 'a' }, b: { id: 'b' }, c: { id: 'c' } }
const base = { groups, assign: { t1: 'a' }, tabs: { t1: {} } }
let n = 0
function t(name, fn) { fn(); n++; console.log('ok:', name) }

t('desligado (padrão): mostra todos os grupos, vazios inclusive', () => {
  assert.deepEqual(visibleGroupIds(['a', 'b', 'c'], base), ['a', 'b', 'c'])
})
t('ligado: esconde os vazios e mantém o que tem aba', () => {
  assert.deepEqual(visibleGroupIds(['a', 'b', 'c'], { ...base, hide: true }), ['a'])
})
t('ligado: vínculo com aba que já não existe conta como vazio', () => {
  assert.deepEqual(visibleGroupIds(['a'], { ...base, tabs: {}, hide: true }), [])
})
t('ligado: grupo recém-criado (vazio) continua visível', () => {
  assert.deepEqual(visibleGroupIds(['a', 'b'], { ...base, hide: true, keep: 'b' }), ['a', 'b'])
})
t('ids que não existem mais são ignorados', () => {
  assert.deepEqual(visibleGroupIds(['x', 'a'], base), ['a'])
})
console.log(`${n} ok`)
