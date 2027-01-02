// P10.1.36 — barra lateral por modo: tabela de destino, exclusividade dos blocos e pendências do Início.
import test from 'node:test'
import assert from 'node:assert/strict'
import { SIDEBAR_INVENTORY, MODE_BLOCKS, itemsWithoutDestination, sharedBlocks, pendingItems, brainIndicators, nextUiMode, projectParamOf } from './sidebarModes.js'
import { modeOfScreen } from './startScreen.js'
import { deriveExecState } from '../components/obrain/execState.js'

test('tabela de destino: nenhum item da barra antiga ficou sem destino', () => {
  assert.deepEqual(itemsWithoutDestination().map(i => i.id), [])
  for (const it of SIDEBAR_INVENTORY) assert.ok(['home', 'abas', 'brain', 'common'].includes(it.dest) && it.via, it.id)
})
test('cada barra mostra só o conteúdo do seu modo (blocos exclusivos)', () => {
  assert.deepEqual(sharedBlocks(), [])
  assert.ok(!MODE_BLOCKS.abas.includes('sb-brains'), 'Abas sem lista de Brains')
  assert.ok(!MODE_BLOCKS.brain.includes('tab-list') && !MODE_BLOCKS.brain.includes('closed-tabs'), 'Brain sem abas')
  assert.ok(!MODE_BLOCKS.home.some(b => MODE_BLOCKS.abas.includes(b) || MODE_BLOCKS.brain.includes(b)))
  for (const id of ['settings', 'menu-global', 'theme', 'mode-switch']) assert.ok(MODE_BLOCKS.common.includes(id))
})
test('modo da barra: Configurações mantém o modo de origem', () => {
  assert.equal(nextUiMode('home', 'home', 'settings', modeOfScreen), 'home')
  assert.equal(nextUiMode('brain', 'obrain', 'settings', modeOfScreen), 'brain')
  assert.equal(nextUiMode(undefined, 'chat', 'settings', modeOfScreen), 'abas')
  assert.equal(nextUiMode('home', 'settings', 'obrain', modeOfScreen), 'brain')
  assert.equal(nextUiMode('brain', 'settings', 'overview', modeOfScreen), 'abas')
})

const run = (o) => ({ id: 'r' + Math.random(), outcome: 'done', report_state: 'none', ...o })
const base = () => ({
  tabs: { a: { name: 'A' }, b: { name: 'B', permId: 'p1' }, c: { name: 'C', busy: true } }, tabOrder: ['a', 'b', 'c'],
  projects: [{ path: 'C:/p/x' }, { path: 'C:/p/y' }], keyMap: { 'C:/p/x': 'kx', 'C:/p/y': 'ky' },
  isInterrupted: (r, t) => deriveExecState(r, null, t) === 'interrupted',
})

test('pendências: zeradas → lista vazia (estado "Nada pendente")', () => {
  assert.deepEqual(pendingItems({ tabs: { a: {} }, tabOrder: ['a'] }), [])
  assert.deepEqual(pendingItems({}), [])
})
test('pendências: contagens corretas e destinos', () => {
  const byProject = {
    kx: { runs: { r1: run({ id: 'r1', report_state: 'available' }), r2: run({ id: 'r2', report_state: 'pending_review' }), r3: run({ id: 'r3', report_state: 'analyzed' }) } },
    ky: { runs: { r4: run({ id: 'r4', outcome: 'unknown', real: { state: 'interrupted' } }), r5: run({ id: 'r5', outcome: null }) } },
  }
  const wrap = [{ run_id: 'w1' }, { run_id: 'w2' }, { run_id: 'w3' }]
  const p = pendingItems({ ...base(), byProject, wrapSuggested: wrap, msgWaiting: { 'C:/p/x': 0, 'C:/p/y': 2 } })
  const by = Object.fromEntries(p.map(i => [i.id, i]))
  assert.equal(by.waiting.count, 1); assert.deepEqual(by.waiting.target, { kind: 'tab', key: 'b' })
  assert.equal(by.reports.count, 2); assert.deepEqual(by.reports.target, { kind: 'brain', project: 'C:/p/x', tab: 'prompts' })
  assert.equal(by.interrupted.count, 1); assert.equal(by.interrupted.target.project, 'C:/p/y')
  assert.equal(by.wrap.count, 3); assert.equal(by.wrap.target.kind, 'wrap')
  assert.equal(by.messages.count, 2); assert.deepEqual(by.messages.target, { kind: 'brain', project: 'C:/p/y', tab: 'mensagens' })
  assert.match(by.wrap.label, /sessões concluídas podem ser fechadas/)
})
test('pendências: execução interrompida não conta como relatório e retomada ao vivo sai da lista', () => {
  const r = run({ id: 'r1', outcome: 'unknown', report_state: 'available', real: { state: 'interrupted' }, tab_key: 'c' })
  const byProject = { kx: { runs: { r1: r } } }
  const live = pendingItems({ ...base(), byProject })               // aba c está ocupada (retomada): não é mais "interrompida"
  assert.equal(live.find(i => i.id === 'interrupted'), undefined)
  assert.equal(live.find(i => i.id === 'reports'), undefined)
  const idle = pendingItems({ ...base(), tabs: { a: {} }, tabOrder: ['a'], byProject })
  assert.equal(idle.find(i => i.id === 'interrupted').count, 1)
  assert.equal(idle.find(i => i.id === 'reports'), undefined)
})
test('projectParamOf: volta do project_key ao caminho usado pelas telas', () => {
  assert.equal(projectParamOf('kx', { 'C:/p/x': 'kx' }, [{ path: 'C:/p/x' }]), 'C:/p/x')
  assert.equal(projectParamOf('zz', {}, []), 'zz')
})
test('indicadores por Brain: execuções ativas e relatórios aguardando', () => {
  const byProject = { kx: { runs: { a: run({ outcome: null }), b: run({ report_state: 'available' }), c: run({ report_state: 'analyzed' }) } } }
  assert.deepEqual(brainIndicators(byProject, { 'C:/p/x': 'kx' }, 'C:/p/x'), { active: 1, interrupted: 0, awaiting: 1 })
  assert.deepEqual(brainIndicators(byProject, {}, 'C:/p/outro'), { active: 0, interrupted: 0, awaiting: 0 })
})

test('P10.1.47 estados do P10.1.45: segundo plano é verde, incompleto é cinza, falha antes de começar não conta', () => {
  const one = (o, tab) => brainIndicators({ k: { runs: { a: run({ id: 'a', tab_key: 't', state: 'sent', outcome: null, ...o }) } } }, { 'C:/p/x': 'k' }, 'C:/p/x', tab ? { t: { path: 'C:/p/x' } } : {})
  for (const tab of [false, true]) {          // aba fora da tela e aba aberta ociosa
    assert.deepEqual(one({ real: { state: 'waiting_bg' } }, tab), { active: 1, interrupted: 0, awaiting: 0 })
    assert.deepEqual(one({ outcome: 'unknown', real: { state: 'interrupted', variant: 'incomplete' } }, tab), { active: 0, interrupted: 1, awaiting: 0 })
    assert.deepEqual(one({ state: 'failed', real: { state: 'failed', variant: 'before_start' } }, tab), { active: 0, interrupted: 0, awaiting: 0 })
  }
})

test('P10.1.47 contagem: ativas agora x interrompidas x concluídas', () => {
  const real = (state, o = {}) => run({ outcome: null, state: 'sent', real: { state }, ...o })
  const runs = {
    a: real('running', { id: 'a' }), b: real('waiting', { id: 'b' }), c: real('waiting_bg', { id: 'c' }),
    d: real('interrupted', { id: 'd', outcome: 'unknown' }), e: real('stopped', { id: 'e' }),
    f: real('completed', { id: 'f', outcome: 'done' }), g: real('stopped', { id: 'g', outcome: 'done' }),
    h: real('interrupted', { id: 'h', closed_at: 1 }), i: real('unknown', { id: 'i' }),
  }
  // sem keyMap (Brain sem execução quando foi lido): acha pela chave normalizada do servidor
  const byProject = { 'C:/p/X': { runs: {} }, 'c:\\p\\x': { runs } }
  assert.deepEqual(brainIndicators(byProject, {}, 'C:/p/X'), { active: 3, interrupted: 2, awaiting: 0 })
  // aba executando sem execução de prompt conta; aba ocupada vence o "interrompido" antigo, sem contar duas vezes
  const tabs = { t: { path: 'C:/p/x', busy: true }, u: { path: 'C:/p/x', permId: 'p' }, v: { path: 'C:/p/x' }, w: { path: 'C:/p/outro', busy: true } }
  assert.deepEqual(brainIndicators({}, {}, 'C:/p/x', tabs), { active: 2, interrupted: 0, awaiting: 0 })
  const old = { k: { runs: { d: { ...runs.d, tab_key: 't' } } } }
  assert.deepEqual(brainIndicators(old, { 'C:/p/x': 'k' }, 'C:/p/x', tabs), { active: 2, interrupted: 0, awaiting: 0 })
})

import { orderBrains, brainSignals } from './sidebarModes.js'
test('P10.1.38 ordem dos Brains: 3 modos, global no topo e desempate', () => {
  const G = { key: 'g', name: 'Brain global', global: true }
  const L = [G,
    { key: 'a', path: 'C:/p/a', name: 'Alfa', last_used: 10 },
    { key: 'b', path: 'C:/p/b', name: 'Beta', last_used: 50, open_tab: true },
    { key: 'c', path: 'C:/p/c', name: 'Cinza', last_used: 90 },
    { key: 'd', path: 'C:/p/d', name: 'Delta', last_used: 20 },
    { key: 'e', path: 'C:/p/e', name: 'Eco' }]
  const names = (o, sg) => orderBrains([...L].reverse(), o, sg).map(i => i.key).join('')
  const ctx = { byProject: { kd: { runs: { r: { outcome: 'running' } } } }, keyMap: { 'C:/p/d': 'kd' }, tabs: { t: { permId: 'x', path: 'c:\\p\\a\\' } } }
  const sg = (i) => brainSignals(i, ctx)
  assert.equal(names('az'), 'gabcde')
  assert.equal(names('recentes'), 'gcbdae')
  // ativos: b (aba aberta), d (execução), a (aguardando você) primeiro, por último uso; depois c, e
  assert.equal(names('ativos', sg), 'gbdacе'.replace('е', 'e'))
  assert.equal(names('ativos', () => ({})), 'gcbdae', 'sem sinais = recentes')
  assert.equal(orderBrains([{ key: 'x', name: 'B' }, { key: 'y', name: 'A' }], 'recentes').map(i => i.key).join(''), 'yx', 'empate de uso = nome')
})

// P10.1.53 — abas abertas x executando
import { brainTabCounts } from './sidebarModes.js'
{
  const tabs = { a: { path: 'C:/p/x' }, b: { path: 'C:/p/x' }, c: { path: 'C:/p/outro', busy: true } }
  const order = ['a', 'b', 'c'], p = { path: 'C:/p/x' }
  assert.deepEqual(brainTabCounts({}, tabs, order, p), { open: 2, running: 0 })
  assert.deepEqual(brainTabCounts({}, { ...tabs, a: { ...tabs.a, busy: true }, b: { ...tabs.b, permId: 'q' } }, order, p), { open: 2, running: 2 })
  const bg = { k: { runs: { r: { id: 'r', tab_key: 'a', state: 'sent', outcome: null, created_at: 1, real: { state: 'waiting_bg' } } } } }
  assert.deepEqual(brainTabCounts(bg, tabs, order, p), { open: 2, running: 1 })
}
