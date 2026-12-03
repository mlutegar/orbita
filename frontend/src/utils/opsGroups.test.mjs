// Rode com:  node src/utils/opsGroups.test.mjs
import assert from 'node:assert/strict'
import { buildBlocks, summaryLabel, parseBgSys } from './opsGroups.js'

let n = 0
function t(name, fn) { fn(); n++; console.log('ok:', name) }
const tool = (name, summary) => ({ type: 'tool', name, summary })
const out = (text, is_error) => ({ type: 'result_out', text, is_error })
const start = (d, ts) => ({ type: 'sys', text: `⏳ Tarefa em segundo plano iniciada: ${d}`, ts })
const end = (d, ts, ok = true, code = 0) => ({ type: 'sys', text: `${ok ? '✅' : '❌'} Tarefa em segundo plano ${ok ? 'concluída' : 'falhou'}: ${d} (código ${code})`, ts })
const asst = text => ({ type: 'assistant', text })

t('texto antigo (sem ids) é reconhecido', () => {
  assert.equal(parseBgSys(start('npm test')).kind, 'start')
  const e = parseBgSys(end('npm test', 1, false, 1))
  assert.deepEqual([e.kind, e.status, e.exit], ['end', 'failed', 1])
  assert.equal(parseBgSys(asst('x')), null)
})

t('uma linha por trecho entre mensagens do Claude', () => {
  const items = [{ type: 'user', text: 'oi' }, tool('Bash', 'ls'), out('a'), tool('Read', 'f'), out('b'), asst('pronto'),
    tool('Bash', 'pwd'), out('/x'), asst('fim')]
  const b = buildBlocks(items)
  assert.deepEqual(b.map(x => x.type), ['single', 'ops', 'single', 'ops', 'single'])
  assert.equal(summaryLabel(b[1].entries), '2 operações · Bash, Read')
  assert.equal(summaryLabel(b[3].entries), '1 operação · Bash')
})

t('início e fim da mesma tarefa viram uma entrada só', () => {
  const items = [tool('Bash', 'x'), start('build', 10), end('build', 15), start('lint', 11)]
  const b = buildBlocks(items, [], true)
  assert.equal(b.length, 1)
  const bg = b[0].entries.filter(e => e.kind === 'bg')
  assert.equal(bg.length, 2)
  assert.deepEqual([bg[0].status, bg[0].ended - bg[0].started], ['completed', 5])
  assert.equal(bg[1].status, 'running')
  assert.equal(summaryLabel(b[0].entries), '1 operação · Bash · 2 tarefas em segundo plano (1 rodando)')
})

t('fim em outro trecho não cria segunda linha', () => {
  const items = [start('srv', 1), asst('rodando'), end('srv', 9)]
  const b = buildBlocks(items)
  assert.deepEqual(b.map(x => x.type), ['ops', 'single'])
  assert.equal(b[0].entries[0].status, 'completed')
})

t('erro: falha de tarefa e de ferramenta são contadas', () => {
  const b = buildBlocks([tool('Bash', 'x'), out('boom', true), start('t', 1), end('t', 2, false, 2)])
  assert.match(summaryLabel(b[0].entries), /2 falhou$/)
})

t('sem fim registrado e aba parada: "lost", não gira para sempre', () => {
  const b = buildBlocks([start('velha', 1)], [], false)
  assert.equal(b[0].entries[0].status, 'lost')
})

t('estado ao vivo vem do painel (bgTasks) e traz o comando completo', () => {
  const live = [{ id: 'a', description: 'srv', command: 'python -m http.server\n--bind 0', status: 'running', started: 5 }]
  const b = buildBlocks([start('srv', 5)], live, true)
  assert.equal(b[0].entries[0].command, 'python -m http.server\n--bind 0')
  assert.equal(b[0].entries[0].label, 'srv')
})

console.log(`${n} testes ok`)
