// Rode com:  node src/utils/projectGroups.test.mjs
import assert from 'node:assert/strict'
import { groupKeysByProject, projectId } from './projectGroups.js'

let n = 0
function t(name, fn) { fn(); n++; console.log('ok:', name) }

const tabs = {
  a: { path: 'C:/proj/Alfa', name: 'a1', projectName: 'Alfa Bonito', busy: true },
  b: { path: 'c:/PROJ/alfa/', name: 'a2', projectName: 'Alfa Bonito', bgTasks: [{ id: '1', status: 'running' }] },
  c: { path: 'C:/proj/beta', name: 'b1', folderName: 'beta' },
  d: { path: 'C:/proj/alfa', name: 'a3' },
  e: { path: 'C:/proj/gama', name: 'g1' },
}
const keys = ['a', 'c', 'b', 'd', 'e']

t('projectId normaliza barras, caixa e barra final', () => {
  assert.equal(projectId(tabs.a), projectId(tabs.b))
})
t('agrupa por projeto na ordem de aparição, com contagem e custo somado', () => {
  const r = groupKeysByProject(keys, tabs, { tabUsd: { a: 1.5, b: 0.25, c: 2 } })
  assert.deepEqual(r.manual, [])
  assert.deepEqual(r.projects.map(p => p.keys), [['a', 'b', 'd'], ['c'], ['e']])
  assert.equal(r.projects[0].name, 'Alfa Bonito')
  assert.equal(r.projects[0].cost, 1.75)
  assert.equal(r.projects[0].working, 1)
  assert.equal(r.projects[0].bg, 1)
})
t('aba em grupo manual fica no grupo manual e NÃO entra nas seções por projeto', () => {
  const r = groupKeysByProject(keys, tabs, { tabGroups: { g1: { name: 'Meu grupo' } }, tabGroupAssign: { b: 'g1' } })
  assert.deepEqual(r.manual, ['b'])
  assert.deepEqual(r.projects[0].keys, ['a', 'd'])
})
t('grupo manual removido (id órfão) não prende a aba', () => {
  const r = groupKeysByProject(['a'], tabs, { tabGroups: {}, tabGroupAssign: { a: 'sumiu' } })
  assert.equal(r.projects.length, 1)
})
t('não altera os dados de entrada', () => {
  const assign = { b: 'g1' }
  const groups = { g1: { name: 'x' } }
  const snap = JSON.stringify([assign, groups, tabs])
  groupKeysByProject(keys, tabs, { tabGroups: groups, tabGroupAssign: assign })
  assert.equal(JSON.stringify([assign, groups, tabs]), snap)
})
console.log(`\n${n} TESTES PASSARAM [OK]`)
