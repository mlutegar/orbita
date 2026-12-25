import test from 'node:test'
import assert from 'node:assert/strict'
import {
  START_PREFS, resolveStartScreen, hasDirectLink, modeOfScreen, abasTarget,
  readStartPref, writeStartPref, readLastMode, writeLastMode, startPrefKey,
} from './startScreen.js'
import { tabsSummary, brainSummary, recentTabs, recentBrains } from './homeSummary.js'

const mem = () => { const m = new Map(); return { getItem: k => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), _m: m } }

test('as 4 opções de abertura existem e o padrão é a Home', () => {
  assert.deepEqual(START_PREFS, ['home', 'abas', 'brain', 'resume'])
  assert.equal(readStartPref(mem(), 7), 'home')
})
test('preferência: persiste por usuário e rejeita valor inválido', () => {
  const s = mem()
  assert.equal(writeStartPref(s, 1, 'brain'), true)
  assert.equal(readStartPref(s, 1), 'brain')
  assert.equal(readStartPref(s, 2), 'home')           // outro usuário não herda
  assert.equal(writeStartPref(s, 1, 'xyz'), false)
  s.setItem(startPrefKey(1), 'lixo')
  assert.equal(readStartPref(s, 1), 'home')
  assert.equal(readStartPref({ getItem() { throw new Error('x') } }, 1), 'home')
})
test('resolveStartScreen: as 4 opções', () => {
  assert.equal(resolveStartScreen({ pref: 'home' }), 'home')
  assert.equal(resolveStartScreen({ pref: 'abas' }), 'picker')
  assert.equal(resolveStartScreen({ pref: 'brain' }), 'obrain')
  assert.equal(resolveStartScreen({ pref: 'resume', lastMode: 'brain' }), 'obrain')
  assert.equal(resolveStartScreen({ pref: 'resume', lastMode: 'abas' }), 'picker')
  assert.equal(resolveStartScreen({ pref: 'resume', lastMode: null }), 'picker')
  assert.equal(resolveStartScreen({}), 'home')
})
test('links diretos ignoram a Home (qualquer preferência)', () => {
  for (const pref of START_PREFS) {
    assert.equal(resolveStartScreen({ pref, search: '?key=abc' }), 'picker')
    assert.equal(resolveStartScreen({ pref, search: '?orbita_file=C%3A%5Cp%5Ca.txt' }), 'picker')
    assert.equal(resolveStartScreen({ pref, search: '?orbita_files=C%3A%5Cp' }), 'picker')
    assert.equal(resolveStartScreen({ pref, hash: '#updates' }), 'picker')
    assert.equal(resolveStartScreen({ pref, hash: '#pair' }), 'picker')
    assert.equal(resolveStartScreen({ pref, secondary: true }), 'picker')
  }
  assert.equal(hasDirectLink('?t=tok'), false)       // ?t= é só o token de acesso: continua indo à Home
  assert.equal(resolveStartScreen({ pref: 'home', search: '?t=tok' }), 'home')
  assert.equal(hasDirectLink('?key='), false)
})
test('modeOfScreen', () => {
  assert.equal(modeOfScreen('home'), 'home')
  assert.equal(modeOfScreen('obrain'), 'brain')
  for (const s of ['chat', 'picker', 'overview', 'terminal', 'settings', 'files']) assert.equal(modeOfScreen(s), 'abas')
})
test('lastMode só aceita abas|brain', () => {
  const s = mem()
  assert.equal(writeLastMode(s, 1, 'home'), false)
  assert.equal(readLastMode(s, 1), null)
  writeLastMode(s, 1, 'brain'); assert.equal(readLastMode(s, 1), 'brain')
})
test('abasTarget: volta à última tela de Abas ou ao chat/Projetos', () => {
  const tabs = { a: {} }
  assert.equal(abasTarget({ lastAbasScreen: 'overview', activeKey: 'a', tabs }), 'overview')
  assert.equal(abasTarget({ lastAbasScreen: 'terminal', activeKey: 'zz', tabs }), 'picker')   // aba sumiu
  assert.equal(abasTarget({ lastAbasScreen: null, activeKey: 'a', tabs }), 'chat')
  assert.equal(abasTarget({ lastAbasScreen: 'home', activeKey: null, tabs }), 'picker')
  assert.equal(abasTarget({ lastAbasScreen: 'obrain', activeKey: 'a', tabs }), 'chat')
})
test('tabsSummary conta abertas, executando e aguardando autorização', () => {
  const tabs = { a: { busy: true }, b: { permId: 'p' }, c: {}, d: { busy: true, permId: 'x' } }
  assert.deepEqual(tabsSummary(tabs, ['a', 'b', 'c', 'd']), { open: 4, running: 1, waiting: 2 })
  assert.deepEqual(tabsSummary({}, []), { open: 0, running: 0, waiting: 0 })
})
test('brainSummary: ativas e relatórios aguardando análise', () => {
  const by = { p1: { runs: { r1: { id: 'r1' }, r2: { id: 'r2', outcome: 'done', report_state: 'pending_review' }, r3: { id: 'r3', outcome: 'done', report_state: 'analyzed' } } }, p2: { runs: { r4: { id: 'r4', outcome: 'failed' } } } }
  assert.deepEqual(brainSummary(by), { active: 1, awaiting: 1 })
  assert.deepEqual(brainSummary({}), { active: 0, awaiting: 0 })
})
test('recentTabs: atenção primeiro, depois a ativa e as mais novas', () => {
  const tabs = { a: { name: 'A' }, b: { name: 'B', busy: true }, c: { name: 'C' }, d: { name: 'D', permId: 'p' }, e: { name: 'E' } }
  const r = recentTabs(tabs, ['a', 'b', 'c', 'd', 'e'], 'a', 4).map(x => x.key)
  assert.deepEqual(r, ['d', 'b', 'a', 'e'])
})
test('recentBrains: último usado primeiro, sem repetir', () => {
  const cfg = { projects: [{ path: 'P1', name: 'Um' }, { path: 'P2', name: 'Dois', available: false }] }
  const r = recentBrains(cfg, { chosen: true, project: 'P2' })
  assert.deepEqual(r.map(x => x.path), ['P2', 'P1'])
  assert.equal(r[0].off, true)
  assert.deepEqual(recentBrains(cfg, { chosen: true, project: 'global' }).map(x => x.path), ['global', 'P1', 'P2'])
  assert.deepEqual(recentBrains(null, null), [])
})
