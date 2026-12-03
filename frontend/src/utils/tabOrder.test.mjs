// Rode com:  node src/utils/tabOrder.test.mjs
import assert from 'node:assert/strict'
import { pruneTabOrder, canCreateTabFromEvent, singleFlight, newRequestId } from './tabOrder.js'
import { suggestFolderName, gitUrlProblem } from './gitUrl.js'

let n = 0
function t(name, fn) { return Promise.resolve(fn()).then(() => { n++; console.log('ok:', name) }) }

await t('prune: some chave fantasma e repetida; mantém a ordem', () => {
  const tabs = { a: {}, b: {} }
  assert.deepEqual(pruneTabOrder(['x', 'b', 'a', 'b', 'y'], tabs), ['b', 'a'])
  assert.deepEqual(pruneTabOrder(null, tabs), [])
})
await t('só "load" cria aba; o resto de chave desconhecida é ignorado', () => {
  assert.equal(canCreateTabFromEvent('load'), true)
  for (const ty of ['assistant', 'tool', 'done', 'bg_task', 'sys', 'busy']) assert.equal(canCreateTabFromEvent(ty), false)
})
await t('request_id é diferente a cada pedido', () => {
  assert.notEqual(newRequestId(), newRequestId())
})
await t('duplo clique: 1 chamada só; depois de terminar, nova chamada é permitida', async () => {
  let calls = 0
  const run = async () => { calls++; await new Promise(r => setTimeout(r, 20)); return 'k' + calls }
  const open = singleFlight(run)
  const [a, b] = await Promise.all([open('p', 1), open('p', 1)])
  assert.equal(calls, 1); assert.equal(a, b)
  const c = await open('p', 1)
  assert.equal(calls, 2); assert.equal(c, 'k2')
  await Promise.all([open('q'), open('r')])           // pedidos diferentes não se bloqueiam
  assert.equal(calls, 4)
})
await t('nome da pasta a partir da URL', () => {
  assert.equal(suggestFolderName('https://github.com/dono/meu-repo.git'), 'meu-repo')
  assert.equal(suggestFolderName('git@github.com:dono/meu-repo.git'), 'meu-repo')
  assert.equal(suggestFolderName('https://github.com/dono/meu-repo/'), 'meu-repo')
  assert.equal(suggestFolderName(''), '')
})
await t('URL: aceita https/ssh/scp e recusa credencial embutida', () => {
  for (const u of ['https://github.com/a/b.git', 'git@github.com:a/b.git', 'ssh://git@github.com/a/b.git', '']) assert.equal(gitUrlProblem(u), '')
  assert.match(gitUrlProblem('https://user:tok@github.com/a/b.git'), /token/)
  assert.match(gitUrlProblem('https://ghp_x@github.com/a/b.git'), /token/)
  assert.match(gitUrlProblem('ftp://x/y'), /inválida/)
  assert.match(gitUrlProblem('a b'), /espaços/)
})
console.log(n + ' testes ok')
