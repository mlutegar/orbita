// node src/utils/brainTabs.test.mjs — P10.1.40: regra de confirmação e estado das abas.
import assert from 'node:assert/strict'
import { closeReasons, tabStateOf, groupTabs, countTabs, indicatorLabels } from './brainTabs.js'

const clean = { open: true, busy: false, pending: false, bg: false, git: { state: 'clean', count: 0 } }
assert.deepEqual(closeReasons({}, clean), [], 'ociosa: fecha direto')
assert.equal(closeReasons({ busy: true }, clean).length, 1, 'executando: confirma')
assert.equal(closeReasons({}, { ...clean, busy: true }).length, 1, 'ocupada só no servidor: confirma')
assert.equal(closeReasons({ permId: 'p' }, clean).length, 1, 'aguardando autorização/pergunta: confirma')
assert.match(closeReasons({}, { ...clean, git: { state: 'dirty', count: 3 } })[0], /não commitadas \(3\)/)
assert.deepEqual(closeReasons({}, { ...clean, git: { state: 'unverifiable', timed_out: false } }), [], 'sem repositório Git: não pede')
assert.equal(closeReasons({}, { ...clean, git: { state: 'unverifiable', timed_out: true } }).length, 1, 'git estourou o tempo: confirma')
assert.equal(closeReasons({}, null).length, 1, 'verificação falhou: confirma')

assert.equal(tabStateOf({ permId: 'p', busy: true }), 'waiting')
assert.equal(tabStateOf({ busy: true }, 'completed'), 'running')
assert.equal(tabStateOf({}, 'completed'), 'done')
assert.equal(tabStateOf({}, 'interrupted'), 'interrupted')
assert.equal(tabStateOf({}, null), 'idle')

const tabs = { a: { path: 'C:\\p\\Alfa', projectName: 'alfa' }, b: { path: 'C:/p/beta', projectName: 'beta' } }
assert.deepEqual(groupTabs(tabs, ['a', 'b'], 'project', 'c:/p/alfa/').map(g => g.keys), [['a']])
assert.equal(groupTabs(tabs, ['a', 'b'], 'all').length, 2)
const moved = { path: 'C:/p/novo', key: 'c:\\p\\alfa', aliases: ['c:\\p\\novo'] }
assert.equal(countTabs(tabs, ['a', 'b'], moved), 1, 'projeto movido: conta pela chave/apelidos, como o open_tab do servidor')
assert.equal(countTabs(tabs, ['a', 'b'], { path: 'C:/p/vazio' }), 0)
assert.equal(indicatorLabels({ tabs: 3 }).tabs, '3 abas abertas')
assert.equal(indicatorLabels({ active: 1 }).run, '1 execução em andamento')
assert.match(indicatorLabels({ active: 2 }, [{ real: { state: 'interrupted' } }, {}]).run, /2 execuções não concluídas \(1 parada/)
assert.equal(indicatorLabels({ awaiting: 1 }).report, '1 relatório aguardando análise')
console.log('brainTabs: OK')
